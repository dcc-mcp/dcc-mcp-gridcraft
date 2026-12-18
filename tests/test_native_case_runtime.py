import base64
import hashlib
import io
import json
import os
import tarfile
from types import SimpleNamespace

import pytest

from scripts import fetch_qualification_runtime as fetch


def archive(path, rows):
    with tarfile.open(path, "w:gz") as output:
        for name, data, kind in rows:
            member = tarfile.TarInfo(name)
            member.type, member.size = kind, len(data) if kind == tarfile.REGTYPE else 0
            output.addfile(member, io.BytesIO(data) if kind == tarfile.REGTYPE else None)


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="qualified Linux extraction requires no-follow")
def test_extract_only_exact_hash_pinned_cli_create_new(monkeypatch, tmp_path):
    data = b"inert fixture bytes; never executed"
    profile = dict(
        fetch.PROFILE,
        cli_member="official/bin/gridcraft-cli",
        cli_bytes=len(data),
        cli_sha256=hashlib.sha256(data).hexdigest(),
    )
    monkeypatch.setattr(fetch, "PROFILE", profile)
    bundle = tmp_path / "release.tar.gz"
    archive(
        bundle, [(profile["cli_member"], data, tarfile.REGTYPE), ("official/gui", b"not extracted", tarfile.REGTYPE)]
    )
    target = fetch.extract_cli(bundle, tmp_path)
    assert target.read_bytes() == data
    assert not (tmp_path / "gui").exists()
    with pytest.raises(FileExistsError):
        fetch.extract_cli(bundle, tmp_path)


@pytest.mark.parametrize(
    "name,kind",
    [
        ("../gridcraft-cli", tarfile.REGTYPE),
        ("/gridcraft-cli", tarfile.REGTYPE),
        ("official/bin/gridcraft-cli", tarfile.SYMTYPE),
    ],
)
def test_extract_rejects_unsafe_path_or_nonregular_selected_cli(monkeypatch, tmp_path, name, kind):
    profile = dict(
        fetch.PROFILE,
        cli_member="official/bin/gridcraft-cli",
        cli_bytes=3,
        cli_sha256=hashlib.sha256(b"abc").hexdigest(),
    )
    monkeypatch.setattr(fetch, "PROFILE", profile)
    bundle = tmp_path / "release.tar.gz"
    archive(bundle, [(name, b"abc", kind)])
    with pytest.raises(ValueError):
        fetch.extract_cli(bundle, tmp_path)
    assert not (tmp_path / "gridcraft-cli").exists()


def test_official_source_licenses_are_hash_checked_before_persist(monkeypatch, tmp_path):
    raw = b"inert source license fixture"
    monkeypatch.setattr(fetch, "LICENSES", {"LICENSE-MIT": hashlib.sha256(raw).hexdigest()})
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        assert kwargs["check"] is True
        return SimpleNamespace(stdout=base64.b64encode(raw).decode() + "\n")

    monkeypatch.setattr(fetch.subprocess, "run", run)
    fetch.fetch_source_licenses(tmp_path)
    assert (tmp_path / "licenses/LICENSE-MIT").read_bytes() == raw
    assert fetch.PROFILE["source_commit"] in " ".join(commands[0])


def test_changed_source_license_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(fetch, "LICENSES", {"LICENSE-MIT": "0" * 64})
    monkeypatch.setattr(
        fetch.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=base64.b64encode(b"changed").decode())
    )
    with pytest.raises(ValueError, match="license/NOTICE differs"):
        fetch.fetch_source_licenses(tmp_path)
    assert not (tmp_path / "licenses/LICENSE-MIT").exists()


def test_fixed_profile_has_the_same_deck_contract_and_no_other_product():
    assert fetch.REPOSITORY == "storytold/gridcraft"
    assert fetch.PROFILE["tag"] == "v0.11.1"
    assert fetch.PROFILE["source_commit"] == "ac8da7d49cbeb4be6aa1ad5869f3d29fe2da8cd9"
    assert json.loads(json.dumps(fetch.LICENSES)) == fetch.LICENSES
