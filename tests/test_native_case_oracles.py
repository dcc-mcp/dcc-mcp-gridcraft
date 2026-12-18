import json

import pytest
from gridcraft_fixtures import VALUES, xlsx

from scripts import gridcraft_case_oracles as oracle
from scripts import native_acceptance as case


def test_independent_fixed_original_xlsx_and_csv_oracles(tmp_path):
    path = tmp_path / "original.xlsx"
    path.write_bytes(xlsx())
    assert oracle.inspect_xlsx(path)["exact_scalar_types"] is True
    path = tmp_path / "original.csv"
    path.write_bytes(oracle.CSV)
    assert oracle.inspect_csv(path)["exact_bytes"] is True
    assert oracle.readback({"sheet": "Sheet1", "range": "A1:C3", "values": VALUES})["frame_total"] == 200


def test_independent_oracle_does_not_treat_one_or_text_as_a_boolean():
    for false_boolean in (1, "TRUE"):
        values = json.loads(json.dumps(VALUES))
        values[1][2] = false_boolean
        with pytest.raises(ValueError):
            oracle.readback({"sheet": "Sheet1", "range": "A1:C3", "values": values})
    with pytest.raises(ValueError):
        oracle.cell({"cell": "C2", "type": "boolean", "value": True}, "C2")


def test_independent_xlsx_oracle_rejects_exact_cell_value_change(tmp_path):
    changed = json.loads(json.dumps(VALUES))
    changed[1][1] = 121
    path = tmp_path / "changed.xlsx"
    path.write_bytes(xlsx(changed))
    with pytest.raises(ValueError):
        oracle.inspect_xlsx(path)


def test_missing_runtime_license_and_changed_profile_are_not_qualification(tmp_path, monkeypatch):
    cli = tmp_path / "not-executed"
    cli.write_bytes(b"inert test-only fixture")
    profile = dict(case.PROFILE, cli_bytes=cli.stat().st_size, cli_sha256=case.sha(cli))
    monkeypatch.setattr(case, "PROFILE", profile)
    receipt = {
        "repository": case.REPOSITORY,
        **profile,
        "license_mit_sha256": case.LICENSES["LICENSE-MIT"],
        "license_apache_sha256": case.LICENSES["LICENSE-APACHE"],
        "notice_sha256": case.LICENSES["NOTICE"],
    }
    case.validate_runtime_provenance(receipt, cli)
    for key in ("source_commit", "tag", "archive_sha256", "cli_sha256", "notice_sha256"):
        with pytest.raises(ValueError):
            case.validate_runtime_provenance(dict(receipt, **{key: "changed"}), cli)


def test_exact_independent_commit_is_required_before_vendor_execution(tmp_path, monkeypatch):
    cli = tmp_path / "never-run"
    cli.write_bytes(b"inert")
    monkeypatch.setattr(case.platform, "system", lambda: "Linux")
    monkeypatch.setattr(case.platform, "machine", lambda: "x86_64")
    calls = []
    monkeypatch.setattr(case.subprocess, "check_output", lambda *a, **k: calls.append(a))
    output = tmp_path / "failed-proof"
    with pytest.raises(ValueError, match="source commit"):
        case.main(
            [
                "--gridcraft-cli",
                str(cli),
                "--gridcraft-provenance",
                str(tmp_path / "unused"),
                "--adapter-source-commit",
                "not-a-head",
                "--output",
                str(output),
            ]
        )
    report = json.loads((output / "gridcraft-native-report.json").read_text())
    assert report["passed"] is False and report["case_source"]["repository"] == "dcc-mcp/dcc-mcp-gridcraft"
    assert not calls
