import json
import sys

import pytest
from gridcraft_fixtures import VALUES

from dcc_mcp_gridcraft import native as n
from dcc_mcp_gridcraft.sdk import NativeOutcomeUnknown


@pytest.fixture
def session(monkeypatch, tmp_path):
    class Peer:
        def __init__(self, config):
            self.config, self.state, self.server_info, self.calls = config, "ready", {"name": "gridcraft"}, []

        def call(self, name, args):
            self.calls.append((name, args))
            value = {"range": "A1:C3", "sheet": "Sheet1", "values": VALUES}
            return {"isError": False, "content": [{"type": "text", "text": json.dumps(value)}]}

        def invalidate(self, reason):
            self.state = "indeterminate"

        def close(self):
            self.state = "closed"

    monkeypatch.setattr(n, "ManagedMcpSession", Peer)
    monkeypatch.setattr(n, "require_publication_support", lambda: None)
    item = n.NativeSession(n.SessionConfig(cli=sys.executable, workspace=tmp_path))
    yield item
    item.close()


def test_only_official_mcp_argv_and_private_cwd_are_used_without_invented_root_flags(session):
    assert session.session.config.args == ("mcp",)
    assert session.session.config.cwd == session.workspace.private
    assert session.workspace.private.parent == session.workspace.root


@pytest.mark.parametrize(
    "name,args",
    [
        ("execute_command", {"command": "file.save"}),
        ("evaluate_formula", {"formula": "WEBSERVICE(x)"}),
        ("set_cell", {"cell": "A1", "input": "=SUM(A2:A3)"}),
        ("new_workbook", {"sample": "sales"}),
        ("open_workbook", {"path": "user.xlsx"}),
        ("save_workbook", {}),
        ("save_workbook", {"path": "../escape.xlsx"}),
        ("save_workbook", {"path": "out.xlsm"}),
        ("write_range", {"range": "A1", "values": [["=IMPORTXML(x)"]]}),
        ("write_range", {"range": "Sheet2!A1", "values": VALUES}),
        ("read_range", {"range": "A:A"}),
        ("read_range", {"range": "A1:C3", "formulas": True}),
        ("get_cell", {"cell": "XFD1048576"}),
        ("inspect_workbook", {"connect": 7979}),
    ],
)
def test_unreviewed_or_unbounded_operations_never_reach_the_peer(session, name, args):
    with pytest.raises((ValueError, FileExistsError)):
        session.call(name, args)
    assert session.session.calls == []


def test_scalar_save_requires_explicit_new_write_and_actual_readback(session):
    with pytest.raises(ValueError):
        session.call("write_range", {"range": "A1", "values": VALUES})
    session.call("new_workbook", {})
    session.call("write_range", {"range": "A1", "values": VALUES})
    with pytest.raises(ValueError, match="readback"):
        session._prepare("save_workbook", {"path": "new.xlsx"})
    session.call("read_range", {"range": "A1:C3"})
    args, output, expected = session._prepare("save_workbook", {"path": "new.xlsx"})
    assert args == {"path": str(session.workspace.private / "new.xlsx")} and output == "new.xlsx"
    assert expected is None
    for tool, arguments in (("new_workbook", {}), ("write_range", {"range": "A1", "values": VALUES})):
        with pytest.raises(ValueError):
            session.call(tool, arguments)


def test_bad_native_scalar_readback_preserves_raw_response_and_revokes_reuse(session, monkeypatch):
    session._values = VALUES
    raw = {
        "isError": False,
        "content": [
            {
                "type": "text",
                "text": json.dumps(
                    {
                        "range": "A1:C3",
                        "sheet": "Sheet1",
                        "values": [["changed"]],
                    }
                ),
            }
        ],
    }
    monkeypatch.setattr(session.session, "call", lambda *_: raw)
    with pytest.raises(NativeOutcomeUnknown) as result:
        session.call("read_range", {"range": "A1:C3"})
    assert result.value.native_result is raw and session.state == "indeterminate"


def test_publication_failure_does_not_hide_raw_mutation_or_replay(session, monkeypatch):
    session._values, session._verified = VALUES, True
    monkeypatch.setattr(session.workspace, "read_private", lambda *a, **k: b"not a workbook")
    with pytest.raises(NativeOutcomeUnknown) as result:
        session.call("save_workbook", {"path": "new.xlsx"})
    assert result.value.native_result["isError"] is False
    assert len(session.session.calls) == 1 and session.state == "indeterminate"


def test_native_mutation_error_revokes_workbook_reuse(session, monkeypatch):
    monkeypatch.setattr(session.session, "call", lambda *_: {"isError": True, "content": []})
    result = session.call("new_workbook", {})
    assert not result["ok"] and session.state == "indeterminate"


def test_native_get_cell_cannot_hide_formula_or_change_boolean_type(session, monkeypatch):
    session._values = VALUES
    raw = {
        "isError": False,
        "content": [
            {
                "type": "text",
                "text": json.dumps(
                    {
                        "cell": "C2",
                        "type": "number",
                        "value": 1,
                        "formula": "=1",
                    }
                ),
            }
        ],
    }
    monkeypatch.setattr(session.session, "call", lambda *_: raw)
    with pytest.raises(NativeOutcomeUnknown):
        session.call("get_cell", {"cell": "C2"})


def test_readonly_discovery_cannot_claim_staged_or_authored_values(session):
    with pytest.raises(ValueError):
        session.call("read_range", {"range": "A1:C3"})
    assert session._values is None and not session._verified


def test_session_configuration_has_bounded_deadlines(tmp_path):
    for timeout in (True, float("nan"), 0, 121):
        with pytest.raises(ValueError):
            n.NativeSession(n.SessionConfig(cli=sys.executable, workspace=tmp_path, timeout=timeout))
