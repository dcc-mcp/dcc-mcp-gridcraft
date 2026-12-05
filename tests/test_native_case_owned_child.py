import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from gridcraft_fixtures import VALUES, xlsx

from scripts import native_acceptance as case


def test_only_own_thread_children_records_are_read_first(tmp_path, monkeypatch):
    own = tmp_path / "self/task/101"
    own.mkdir(parents=True)
    (own / "children").write_text("71 72\n")
    foreign = tmp_path / "999"
    foreign.mkdir()
    (foreign / "stat").write_text("foreign must never be read")
    original = Path.read_text
    calls = []

    def read(path, *args, **kwargs):
        calls.append(path)
        assert path.name == "children"
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert case.owned_children(tmp_path) == {71, 72}
    assert calls == [own / "children"]


@pytest.mark.parametrize("after", [set(), {71, 72}, {71}])
def test_missing_ambiguous_or_preexisting_child_cannot_grant_metadata_access(monkeypatch, tmp_path, after):
    before = {71} if after == {71} else set()
    monkeypatch.setattr(case, "owned_children", lambda *_: after)
    monkeypatch.setattr(Path, "read_text", lambda *a, **k: pytest.fail("no PID metadata before ownership proof"))
    with pytest.raises(ValueError, match="newly owned"):
        case.owned_child(tmp_path / "cli", tmp_path, before, {}, lambda: None, tmp_path)


@pytest.fixture
def metadata(tmp_path, monkeypatch):
    pid = tmp_path / "71"
    pid.mkdir()
    fields = ["S", str(os.getpid())] + ["0"] * 17 + ["101"]
    (pid / "stat").write_text("71 (gridcraft-cli) " + " ".join(fields))
    cli, cwd = tmp_path / "gridcraft-cli", tmp_path / "private"
    (pid / "cmdline").write_bytes(os.fsencode(cli) + b"\0mcp\0")
    calls = []
    text, data = Path.read_text, Path.read_bytes

    def read_text(path, *args, **kwargs):
        calls.append(path.name)
        return text(path, *args, **kwargs)

    def read_bytes(path, *args, **kwargs):
        calls.append(path.name)
        return data(path, *args, **kwargs)

    def readlink(path):
        calls.append(path.name)
        return cli if path.name == "exe" else cwd

    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    monkeypatch.setattr(Path, "readlink", readlink)
    return cli, cwd, calls


def test_new_own_child_proof_precedes_every_metadata_read_and_retains_birth(monkeypatch, tmp_path, metadata):
    cli, cwd, calls = metadata
    lookups = []
    monkeypatch.setattr(case, "owned_children", lambda *_: lookups.append(True) or {71})
    receipt, persisted = {}, []
    case.owned_child(cli, cwd, set(), receipt, lambda: persisted.append(dict(receipt)), tmp_path)
    assert calls == ["stat", "exe", "cwd", "cmdline"] and len(lookups) == 5
    assert receipt["identity_verified"] and receipt["birth_ticks"] == 101
    assert receipt["argv"] == [str(cli), "mcp"] and len(persisted) == 6


@pytest.mark.parametrize("lost_at", range(4))
def test_lost_direct_ownership_prevents_the_next_metadata_read(monkeypatch, tmp_path, metadata, lost_at):
    cli, cwd, calls = metadata
    membership = [{71}] * (lost_at + 1) + [set()]
    monkeypatch.setattr(case, "owned_children", lambda *_: membership.pop(0))
    with pytest.raises(ValueError, match="no metadata lookup"):
        case.owned_child(cli, cwd, set(), {}, lambda: None, tmp_path)
    assert calls == ["stat", "exe", "cwd", "cmdline"][:lost_at]


@pytest.mark.parametrize("children,expected", [(set(), True), ({71}, False)])
def test_release_never_reads_old_or_reused_pid_metadata(monkeypatch, tmp_path, children, expected):
    monkeypatch.setattr(case, "owned_children", lambda *_: children)
    monkeypatch.setattr(Path, "read_text", lambda *a, **k: pytest.fail("old or reused PID metadata must not be read"))
    identity = {"pid": 71, "birth_ticks": 101}
    assert case.child_released(identity, tmp_path) is expected and identity["birth_ticks"] == 101


def test_real_core_assetsync_conflict_and_materialization_use_complete_public_arguments(tmp_path):
    create = tmp_path / "create"
    create.mkdir()
    source = create / "shot-manifest.xlsx"
    source.write_bytes(xlsx())
    report = {"checks": []}
    path = case.handoff(SimpleNamespace(output=tmp_path), report)
    assert path.read_bytes() == source.read_bytes()
    assert (
        report["asset_sync"]["revision"]["mime"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert len(report["checks"]) == 4
    assert VALUES[1][1] + VALUES[2][1] == 200
