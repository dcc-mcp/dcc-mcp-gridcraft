import json
import os
import socket
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from gridcraft_fixtures import VALUES

from dcc_mcp_gridcraft import native as native_module
from dcc_mcp_gridcraft.admission import inspect_xlsx
from dcc_mcp_gridcraft.server import GridCraftMcpServer
from scripts.gridcraft_case_client import McpClient


def unique(tools, suffix):
    names = [row["name"] for row in tools if row["name"] == suffix or row["name"].endswith("__" + suffix)]
    assert len(names) == 1
    return names[0]


@pytest.fixture
def fake_native(monkeypatch):
    original = native_module.ManagedMcpSession
    configurations = []

    def session(config):
        configurations.append(config)
        return original(
            replace(config, binary=sys.executable, args=[str(Path(__file__).with_name("gridcraft_fake_native.py"))])
        )

    monkeypatch.setattr(native_module, "ManagedMcpSession", session)
    return configurations


def connect(instance):
    handle = instance.start(install_atexit_hook=False)
    client = McpClient(handle.mcp_url())
    initialized = client.request(
        "initialize",
        {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "grid-inert-core-proof", "version": "1"},
        },
    )
    client.request("notifications/initialized", {}, notification=True)
    assert initialized["serverInfo"]["name"] == "dcc-mcp-gridcraft"
    loaded = client.call(unique(client.tools(), "load_skill"), {"skill_name": "gridcraft-core"})
    assert loaded["loaded"] and loaded["tool_count"] == 3
    return handle, client, client.tools()


def test_real_core_http_skill_route_uses_one_owned_synthetic_mcp_child(fake_native, tmp_path):
    instance = GridCraftMcpServer(cli=sys.executable, workspace=tmp_path, port=0, registry_dir=tmp_path / "registry")
    try:
        handle, client, tools = connect(instance)
        assert len(fake_native) == 1 and fake_native[0].args == ("mcp",)
        assert fake_native[0].cwd == instance.native.workspace.private
        for suffix in ("native_tools", "native_describe", "native_call"):
            row = next(row for row in tools if row["name"] == unique(tools, suffix))
            assert [
                row["annotations"][name]
                for name in (
                    "readOnlyHint",
                    "destructiveHint",
                    "idempotentHint",
                    "openWorldHint",
                )
            ] == ([False, True, False, False] if suffix == "native_call" else [True, False, True, False])
        catalog = client.call(unique(tools, "native_tools"), {})
        catalog = catalog.get("result", catalog)
        assert catalog["server_info"]["name"] == "gridcraft"
        assert any(row["name"] == "execute_command" and row["adapter_callable"] is False for row in catalog["tools"])
        result = client.call(unique(tools, "native_call"), {"name": "inspect_workbook", "arguments": {}})
        result = result.get("result", result)
        assert result["ok"] and json.loads(result["native"]["content"][0]["text"])["sheets"][0]["name"] == "Sheet1"
        with pytest.raises(RuntimeError):
            client.call(
                unique(tools, "native_call"), {"name": "execute_command", "arguments": {"command": "file.save"}}
            )
    finally:
        instance.stop()
    assert instance.native.state == "closed"
    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", handle.port)) != 0


@pytest.mark.skipif(os.name != "posix", reason="actual no-follow snapshot publication is a POSIX contract")
def test_owned_synthetic_roundtrip_checks_scalar_types_and_new_xlsx_csv_snapshots(fake_native, tmp_path):
    create, reopen = tmp_path / "create", tmp_path / "reopen"
    create.mkdir()
    reopen.mkdir()
    first = GridCraftMcpServer(cli=sys.executable, workspace=create, port=0, registry_dir=tmp_path / "registry1")
    try:
        _, client, tools = connect(first)
        name = unique(tools, "native_call")
        for tool, args in [
            ("new_workbook", {}),
            ("write_range", {"range": "A1", "values": VALUES}),
            ("read_range", {"range": "A1:C3"}),
            ("get_cell", {"cell": "C2"}),
            ("save_workbook", {"path": "created.xlsx"}),
            ("save_workbook", {"path": "created.csv"}),
        ]:
            value = client.call(name, {"name": tool, "arguments": args})
            assert value.get("result", value)["ok"]
    finally:
        first.stop()
    assert inspect_xlsx((create / "created.xlsx").read_bytes())["values"] == VALUES
    second = GridCraftMcpServer(
        cli=sys.executable,
        port=0,
        workspace=reopen,
        registry_dir=tmp_path / "registry2",
        input_paths={"input.xlsx": create / "created.xlsx"},
    )
    try:
        _, client, tools = connect(second)
        name = unique(tools, "native_call")
        for tool, args in [
            ("open_workbook", {"path": "input.xlsx"}),
            ("read_range", {"range": "A1:C3"}),
            ("get_cell", {"cell": "B2"}),
            ("save_workbook", {"path": "reopened.xlsx"}),
            ("save_workbook", {"path": "reopened.csv"}),
        ]:
            value = client.call(name, {"name": tool, "arguments": args})
            assert value.get("result", value)["ok"]
    finally:
        second.stop()
    assert len(fake_native) == 2 and fake_native[0].cwd != fake_native[1].cwd
    assert (reopen / "reopened.csv").read_bytes() == (create / "created.csv").read_bytes()
