"""Opt-in actual GridCraft scalar XLSX/CSV save/fresh-reopen qualification."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import socket
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

if __package__:
    from .fetch_qualification_runtime import LICENSES, PROFILE, REPOSITORY
    from .gridcraft_case_client import McpClient
    from .gridcraft_case_oracles import VALUES, cell, inspect_csv, inspect_xlsx, native_json, readback, require
else:
    from fetch_qualification_runtime import LICENSES, PROFILE, REPOSITORY
    from gridcraft_case_client import McpClient
    from gridcraft_case_oracles import VALUES, cell, inspect_csv, inspect_xlsx, native_json, readback, require


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(report, condition, name):
    report["checks"].append({"name": name, "ok": bool(condition)})
    require(condition, name)


def exception_receipt(exc):
    receipt = {"type": type(exc).__name__, "message": str(exc)[:1500]}
    if exc.args and isinstance(exc.args[0], dict):
        receipt["mcp_response"] = exc.args[0]
    if hasattr(exc, "response"):
        receipt["mcp_response"] = exc.response
    return receipt


def select_tool_name(names, suffix):
    matches = [name for name in names if name == suffix or name.endswith("__" + suffix)]
    require(len(matches) == 1, "one uniquely advertised Core action required: " + suffix)
    return matches[0]


def initialize(client, report):
    result = client.request(
        "initialize",
        {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "gridcraft-scalar-qualification", "version": "1"},
        },
    )
    client.request("notifications/initialized", {}, notification=True)
    check(report, result["serverInfo"]["name"] == "dcc-mcp-gridcraft", "actual independent Core identity")
    loaded = client.call(
        select_tool_name([row["name"] for row in client.tools()], "load_skill"), {"skill_name": "gridcraft-core"}
    )
    check(report, loaded.get("loaded") is True, "packaged independent GridCraft Skill loaded")
    rows = client.tools()
    report.setdefault("core_discovery", []).append({"loaded": loaded, "tools_list": rows})
    return lambda suffix: select_tool_name([row["name"] for row in rows], suffix)


def validate_runtime_provenance(provenance, cli):
    require(provenance.get("repository") == REPOSITORY, "official product source differs")
    for key, expected in PROFILE.items():
        require(provenance.get(key) == expected, "fixed official runtime differs: " + key)
    for key, name in (
        ("license_mit_sha256", "LICENSE-MIT"),
        ("license_apache_sha256", "LICENSE-APACHE"),
        ("notice_sha256", "NOTICE"),
    ):
        require(provenance.get(key) == LICENSES[name], "fixed official source license differs: " + key)
    require(
        cli.stat().st_size == PROFILE["cli_bytes"] and sha(cli) == PROFILE["cli_sha256"], "official CLI bytes differ"
    )


def owned_child(cli, workspace):
    """Read metadata only for this process's exact CLI/private-cwd child."""
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            if int(fields[1]) != os.getpid():
                continue
            if (entry / "exe").resolve(strict=True) != cli or (entry / "cwd").resolve(strict=True) != workspace:
                continue
            argv = (entry / "cmdline").read_bytes().split(b"\0")[:-1]
            if argv != [os.fsencode(cli), b"mcp"]:
                continue
            found.append(
                {
                    "pid": int(entry.name),
                    "parent_pid": os.getpid(),
                    "birth_ticks": int(fields[19]),
                    "argv": [str(cli), "mcp"],
                    "private_workspace": workspace.name,
                }
            )
        except (OSError, ValueError, IndexError):
            continue
    require(len(found) == 1, "exactly one independently owned official CLI child required")
    return found[0]


def child_released(identity):
    try:
        fields = Path(f"/proc/{identity['pid']}/stat").read_text().rsplit(")", 1)[1].split()
        return int(fields[19]) != identity["birth_ticks"]
    except (OSError, ValueError, IndexError):
        return True


def phase(args, label, inputs, steps, report):
    from dcc_mcp_gridcraft import GridCraftMcpServer

    directory = args.output / label
    directory.mkdir(mode=0o700)
    evidence = {"phase": label, "attempts": [], "passed": False}
    report["phases"].append(evidence)
    with tempfile.TemporaryDirectory(prefix="registry-", dir=directory) as registry:
        instance = GridCraftMcpServer(
            cli=args.gridcraft_cli, workspace=directory, input_paths=inputs, registry_dir=registry, port=0
        )
        client, port = None, None
        try:
            handle = instance.start(install_atexit_hook=False)
            port = handle.port
            evidence["owned_child"] = owned_child(args.gridcraft_cli, instance.native.workspace.private)
            evidence["native_identity"] = instance.native.server_info
            evidence["input_receipts"] = instance.input_receipts
            client = McpClient(handle.mcp_url())
            name = initialize(client, report)
            catalog = client.call(name("native_tools"), {})
            evidence["catalog_mcp_result"] = catalog
            catalog = catalog.get("result", catalog)
            check(
                report,
                {tool for tool, _ in steps} <= {row["name"] for row in catalog["tools"]},
                "installed native schemas cover the bounded phase",
            )
            for tool, arguments in steps:
                attempt = {"tool": tool, "arguments": arguments}
                evidence["attempts"].append(attempt)
                try:
                    raw = client.call(name("native_call"), {"name": tool, "arguments": arguments})
                    attempt["mcp_result"] = raw
                    result = raw.get("result", raw)
                    attempt["result"] = result
                    payload = native_json(result)
                    attempt["native_payload"] = payload
                    check(report, True, "actual native completed: " + tool)
                    if tool == "read_range":
                        attempt["oracle"] = readback(payload)
                        check(report, True, "exact original scalar values/types and frame total read back")
                    if tool == "get_cell":
                        cell(payload, arguments["cell"])
                        check(report, True, "actual cell type/value and absence of formula: " + arguments["cell"])
                    if tool == "inspect_workbook":
                        check(
                            report,
                            len(payload.get("sheets", [])) == 1 and payload.get("names") == [],
                            "one actual sheet and no defined formula names",
                        )
                    if tool == "open_workbook":
                        check(
                            report, payload.get("warnings") == [], "fresh native XLSX open reports no import warnings"
                        )
                except BaseException as exc:
                    attempt["error"] = exception_receipt(exc)
                    raise
            evidence["passed"] = True
        except BaseException as exc:
            evidence["error"] = exception_receipt(exc)
            raise
        finally:
            failed = sys.exc_info()[0] is not None
            if client is not None:
                evidence["mcp_requests"] = client.counter
            try:
                instance.stop()
                if "owned_child" in evidence:
                    check(report, child_released(evidence["owned_child"]), "owned official CLI child released")
                    evidence["owned_child_released"] = True
                if port is not None:
                    with socket.socket() as probe:
                        check(report, probe.connect_ex(("127.0.0.1", port)) != 0, "owned Core listener closed")
            except BaseException as exc:
                evidence["passed"] = False
                evidence["cleanup_error"] = exception_receipt(exc)
                report.setdefault("cleanup_errors", []).append(evidence["cleanup_error"])
                if not failed:
                    raise


def handoff(args, report):
    from dcc_mcp_core import AssetSyncConflictError, FileAssetSyncStore

    source = args.output / "create/shot-manifest.xlsx"
    store = FileAssetSyncStore(args.output / "asset-sync")
    revision = store.publish(
        source,
        channel_id="gridcraft-shot-manifest",
        asset_id="shots",
        format="xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        expected_head_revision=0,
        metadata={"original_example": True, "formulas": False},
    )
    manifest = revision.to_dict()
    report["asset_sync"] = {"revision": manifest}
    check(
        report, revision.revision == 1 and revision.digest == "sha256:" + sha(source), "Core immutable XLSX revision1"
    )
    check(report, str(args.output) not in json.dumps(manifest), "asset manifest has no process-local root path")
    conflict = False
    try:
        store.publish(
            source, channel_id="gridcraft-shot-manifest", asset_id="shots", format="xlsx", expected_head_revision=0
        )
    except AssetSyncConflictError:
        conflict = True
    check(
        report,
        conflict and store.read_head("gridcraft-shot-manifest", "shots").to_dict() == manifest,
        "stale AssetSync writer conflicts without changing head",
    )
    destination = args.output / "materialized"
    destination.mkdir(mode=0o700)
    result = store.materialize(revision, destination)
    check(
        report, result.parent == destination and sha(result) == sha(source), "exact XLSX materialized into owned root"
    )
    report["asset_sync"]["materialized_sha256"] = sha(result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gridcraft-cli", type=Path, required=True)
    parser.add_argument("--gridcraft-provenance", type=Path, required=True)
    parser.add_argument("--adapter-source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    require(
        platform.system() == "Linux" and platform.machine().lower() in {"amd64", "x86_64"},
        "audited native case requires Linux x86_64",
    )
    args.gridcraft_cli = args.gridcraft_cli.resolve(strict=True)
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    report = {
        "passed": False,
        "checks": [],
        "phases": [],
        "gui_verified": False,
        "excel_consumer_verified": False,
        "formula_execution_enabled": False,
        "case_source": {
            "repository": "dcc-mcp/dcc-mcp-gridcraft",
            "package": "dcc-mcp-gridcraft",
            "source_commit": args.adapter_source_commit,
            "script_sha256": sha(Path(__file__)),
        },
        "official_runtime_target": {"repository": REPOSITORY, **PROFILE},
        "original_values": VALUES,
        "versions": {},
    }
    try:
        require(re.fullmatch(r"[0-9a-f]{40}", args.adapter_source_commit), "exact independent source commit required")
        provenance = json.loads(args.gridcraft_provenance.read_text())
        report["runtime_provenance"] = provenance
        validate_runtime_provenance(provenance, args.gridcraft_cli)
        check(report, True, "audited source/license/archive/CLI hash and size all match")
        report["versions"] = {name: version(name) for name in ("dcc-mcp-gridcraft", "dcc-mcp-core", "mcp")}
        report["native_reported_version"] = subprocess.check_output(
            [str(args.gridcraft_cli), "--version"], text=True, timeout=20
        ).strip()
        phase(
            args,
            "create",
            {},
            [
                ("new_workbook", {}),
                ("write_range", {"range": "A1", "values": VALUES}),
                ("read_range", {"range": "A1:C3"}),
                ("get_cell", {"cell": "A2"}),
                ("get_cell", {"cell": "B2"}),
                ("get_cell", {"cell": "C2"}),
                ("get_cell", {"cell": "C3"}),
                ("inspect_workbook", {}),
                ("save_workbook", {"path": "shot-manifest.xlsx"}),
                ("save_workbook", {"path": "shot-manifest.csv"}),
            ],
            report,
        )
        inspect_xlsx(args.output / "create/shot-manifest.xlsx")
        inspect_csv(args.output / "create/shot-manifest.csv")
        materialized = handoff(args, report)
        before = sha(materialized)
        phase(
            args,
            "reopen",
            {"input.xlsx": materialized},
            [
                ("open_workbook", {"path": "input.xlsx"}),
                ("read_range", {"range": "A1:C3"}),
                ("get_cell", {"cell": "A3"}),
                ("get_cell", {"cell": "B3"}),
                ("get_cell", {"cell": "C3"}),
                ("inspect_workbook", {}),
                ("save_workbook", {"path": "reopened.xlsx"}),
                ("save_workbook", {"path": "reopened.csv"}),
            ],
            report,
        )
        report["xlsx_oracles"] = [
            inspect_xlsx(args.output / path)
            for path in (
                "create/shot-manifest.xlsx",
                "reopen/reopened.xlsx",
            )
        ]
        report["csv_oracles"] = [
            inspect_csv(args.output / path)
            for path in (
                "create/shot-manifest.csv",
                "reopen/reopened.csv",
            )
        ]
        check(report, sha(materialized) == before, "fresh native reopen leaves Core input XLSX unchanged")
        identities = [(row["owned_child"]["pid"], row["owned_child"]["birth_ticks"]) for row in report["phases"]]
        check(report, len(set(identities)) == 2, "save and reopen use two distinct newly owned native children")
        report["native_steps"] = sum(len(row["attempts"]) for row in report["phases"])
        report["artifacts"] = [
            {"path": str(path.relative_to(args.output)), "bytes": path.stat().st_size, "sha256": sha(path)}
            for folder in ("create", "reopen")
            for path in sorted((args.output / folder).iterdir())
            if path.is_file()
        ]
        report["passed"] = True
    except BaseException as exc:
        report["error"] = exception_receipt(exc)
        raise
    finally:
        (args.output / "gridcraft-native-report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({"passed": report["passed"], "checks": len(report["checks"])}))


if __name__ == "__main__":
    main()
