import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import dcc_mcp_gridcraft
from scripts import native_acceptance as case


@pytest.mark.parametrize("fault", ["native_error", "malformed_json", "wrong_values", "mcp_error"])
def test_native_attempt_preserves_raw_result_before_oracle_and_separate_cleanup_error(monkeypatch, tmp_path, fault):
    response = {"isError": True, "content": [{"type": "text", "text": "full MCP diagnostic " * 1000}]}
    text = "not JSON" if fault == "malformed_json" else json.dumps({"sheet": "Sheet1", "range": "A1:C3", "values": []})
    result = {
        "ok": fault != "native_error",
        "outcome": "completed",
        "native": {"isError": fault == "native_error", "content": [{"type": "text", "text": text}]},
    }

    class Server:
        def __init__(self, **kwargs):
            self.native = SimpleNamespace(
                workspace=SimpleNamespace(private=kwargs["workspace"]), server_info={"name": "gridcraft"}
            )
            self.input_receipts = []

        def start(self, **kwargs):
            return SimpleNamespace(port=None, mcp_url=lambda: "fixture://no-network")

        def stop(self):
            raise OSError("separate synthetic cleanup failure")

    class Client:
        def __init__(self, *_):
            self.counter = 0

        def call(self, name, args):
            self.counter += 1
            if name == "native_tools":
                return {"tools": [{"name": "read_range"}]}
            if fault == "mcp_error":
                raise RuntimeError(response)
            return {"result": result}

    monkeypatch.setattr(dcc_mcp_gridcraft, "GridCraftMcpServer", Server)
    monkeypatch.setattr(case, "McpClient", Client)
    monkeypatch.setattr(case, "owned_children", lambda: set())
    monkeypatch.setattr(case, "owned_child", lambda *_: {"pid": 1, "birth_ticks": 1})
    monkeypatch.setattr(case, "initialize", lambda *_: lambda suffix: suffix)
    report = {"checks": [], "phases": []}
    with pytest.raises((ValueError, RuntimeError)) as caught:
        case.phase(
            SimpleNamespace(gridcraft_cli=Path("never-executed"), output=tmp_path),
            "synthetic",
            {},
            [("read_range", {"range": "A1:C3"})],
            report,
        )
    assert not isinstance(caught.value, OSError)
    phase = report["phases"][0]
    attempt = phase["attempts"][0]
    assert phase["passed"] is False
    if fault == "mcp_error":
        assert attempt["error"]["mcp_response"] == response
    else:
        assert attempt["mcp_result"] == {"result": result} and attempt["result"] == result
    assert phase["cleanup_error"]["type"] == "OSError"
    assert report["cleanup_errors"] == [phase["cleanup_error"]]
