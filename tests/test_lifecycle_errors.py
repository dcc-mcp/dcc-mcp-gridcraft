from types import SimpleNamespace

import pytest

from dcc_mcp_gridcraft import server


def raised(error):
    def fail(*args, **kwargs):
        raise error

    return fail


def instance(primary=None, cleanup=None):
    value = object.__new__(server.GridCraftMcpServer)
    value._handle = None
    value.cleanup_errors = []
    value.native = SimpleNamespace(
        state="ready",
        list_tools=raised(primary) if primary else lambda: [],
        close=raised(cleanup) if cleanup else lambda: None,
    )
    return value


@pytest.mark.parametrize("stage", ["handshake", "core_start"])
def test_start_preserves_primary_identity_and_separate_cleanup_diagnostics(monkeypatch, stage):
    primary, secondary = ValueError("primary start failure"), RuntimeError("secondary native cleanup")
    item = instance(primary if stage == "handshake" else None, secondary)
    monkeypatch.setattr(server.AdapterReadinessBinder, "bind_headless", lambda *a, **k: object())
    monkeypatch.setattr(server.DccServerBase, "start", raised(primary))
    with pytest.raises(ValueError) as caught:
        item.start()
    assert caught.value is primary
    assert primary.dcc_mcp_cleanup_errors == item.cleanup_errors
    assert item.cleanup_errors == [{"phase": "start", "type": "RuntimeError", "message": "secondary native cleanup"}]


def test_zero_process_handshake_failure_keeps_valueerror_without_replaying_start(monkeypatch):
    primary, secondary = ValueError("handshake failed with no native process"), RuntimeError("native close failed")
    calls = []

    class StubNative:
        state = "closed"

        def list_tools(self):
            calls.append("list_tools")
            raise primary

        def close(self):
            calls.append("close")
            raise secondary

    item = object.__new__(server.GridCraftMcpServer)
    item._handle = None
    item.cleanup_errors = []
    item.native = StubNative()
    monkeypatch.setattr(server.AdapterReadinessBinder, "bind_headless", lambda *a, **k: calls.append("bind"))
    monkeypatch.setattr(server.DccServerBase, "start", lambda *a, **k: calls.append("core_start"))
    with pytest.raises(ValueError) as caught:
        item.start()
    assert caught.value is primary
    assert calls == ["list_tools", "close"]
    assert primary.dcc_mcp_cleanup_errors == item.cleanup_errors
    assert item.cleanup_errors == [{"phase": "start", "type": "RuntimeError", "message": "native close failed"}]


def test_constructor_retains_primary_and_cleanup_even_without_an_exposed_instance(monkeypatch, tmp_path):
    primary, secondary = ValueError("primary staged-input failure"), RuntimeError("secondary native cleanup")
    monkeypatch.setattr(
        server, "NativeSession", lambda _: SimpleNamespace(stage_input=raised(primary), close=raised(secondary))
    )
    with pytest.raises(ValueError) as caught:
        server.GridCraftMcpServer(workspace=tmp_path, input_paths={"input.xlsx": "synthetic-never-read"})
    assert caught.value is primary
    assert primary.dcc_mcp_cleanup_errors == [
        {"phase": "constructor", "type": "RuntimeError", "message": "secondary native cleanup"}
    ]


def test_stop_preserves_core_primary_when_native_cleanup_also_fails(monkeypatch):
    primary, secondary = ValueError("primary Core stop failure"), RuntimeError("secondary native cleanup")
    item = instance(cleanup=secondary)
    monkeypatch.setattr(server.DccServerBase, "stop", raised(primary))
    with pytest.raises(ValueError) as caught:
        item.stop()
    assert caught.value is primary and primary.dcc_mcp_cleanup_errors == item.cleanup_errors
    assert item.cleanup_errors[0]["phase"] == "stop"


def test_cleanup_failure_without_primary_is_fatal_and_recorded(monkeypatch):
    secondary = RuntimeError("sole native cleanup failure")
    item = instance(cleanup=secondary)
    monkeypatch.setattr(server.DccServerBase, "stop", lambda *a, **k: None)
    with pytest.raises(RuntimeError) as caught:
        item.stop()
    assert caught.value is secondary and item.cleanup_errors[0]["message"] == "sole native cleanup failure"
