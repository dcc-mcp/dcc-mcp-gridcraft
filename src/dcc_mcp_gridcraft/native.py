"""Reviewed product policy around one owned official GridCraft MCP SDK session."""

from __future__ import annotations

import copy
import json
import threading
from dataclasses import dataclass
from pathlib import Path

from .admission import MAX_BYTES, cell_position, inspect_xlsx, range_name, same_values, table, validate_export
from .host import resolve_cli
from .sdk import ManagedMcpSession, NativeOutcomeUnknown, StdioMcpConfig
from .workspace import Workspace, logical_name, require_publication_support

REVIEWED_TOOLS = frozenset(
    {
        "new_workbook",
        "write_range",
        "read_range",
        "get_cell",
        "inspect_workbook",
        "open_workbook",
        "save_workbook",
    }
)
READ_ONLY = frozenset({"read_range", "get_cell", "inspect_workbook"})


@dataclass(frozen=True)
class SessionConfig:
    cli: str | Path | None
    workspace: str | Path
    timeout: float = 30


def closed(args, allowed, required=()):
    if not isinstance(args, dict) or set(args) - set(allowed) or not set(required) <= set(args):
        raise ValueError("arguments are outside the reviewed GridCraft operation")


def native_payload(result):
    texts = [row["text"] for row in result.get("content", []) if row.get("type") == "text"]
    if len(texts) != 1:
        raise ValueError("one native JSON text response is required")
    value = json.loads(texts[0])
    if not isinstance(value, dict):
        raise ValueError("native scalar response must be an object")
    return value


class NativeSession:
    def __init__(self, config: SessionConfig):
        self.config = config
        self._operation_lock = threading.RLock()
        self.binary, self.binary_source = resolve_cli(config.cli)
        if self.binary is None:
            raise FileNotFoundError("GridCraft CLI not found; configure GRIDCRAFT_CLI or cli explicitly")
        self.workspace = Workspace(Path(config.workspace))
        self.session = ManagedMcpSession(
            StdioMcpConfig(
                product="gridcraft",
                binary=self.binary,
                args=["mcp"],
                cwd=self.workspace.private,
                timeout=config.timeout,
            )
        )
        self._staged: dict[str, bytes] = {}
        self._values: list | None = None
        self._verified = False

    @property
    def state(self):
        return self.session.state

    @property
    def server_info(self):
        return self.session.server_info

    def list_tools(self):
        return [dict(tool, adapter_callable=tool["name"] in REVIEWED_TOOLS) for tool in self.session.list_tools()]

    def describe_tool(self, name):
        return dict(self.session.describe_tool(name), adapter_callable=name in REVIEWED_TOOLS)

    def stage_input(self, source, name=None):
        with self._operation_lock:
            if self.state not in {"new", "ready"}:
                raise RuntimeError("cannot stage input in a closed or indeterminate session")
            filename = logical_name(name if name is not None else Path(source).name)
            if Path(filename).suffix.lower() != ".xlsx":
                raise ValueError("only admitted original scalar XLSX input is reviewed")
            receipt = self.workspace.stage(Path(source), filename)
            data = self.workspace.read_private(filename, limit=MAX_BYTES)
            inspect_xlsx(data)
            self._staged[filename] = data
            return receipt

    def _prepare(self, name, arguments):
        if self.state not in {"new", "ready"}:
            raise RuntimeError("owned session is closed or indeterminate; do not replay")
        if name not in REVIEWED_TOOLS:
            raise ValueError("native tool is outside the reviewed GridCraft policy")
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be an object")
        try:
            if len(json.dumps(arguments, allow_nan=False).encode()) > 16 * 1024:
                raise ValueError("arguments exceed sixteen KiB")
            args = copy.deepcopy(arguments)
        except (TypeError, OverflowError, RecursionError) as exc:
            raise ValueError("arguments must be finite bounded JSON") from exc
        if name not in READ_ONLY:
            require_publication_support()
        output, expected = None, None
        if name in {"new_workbook", "inspect_workbook"}:
            closed(args, ())
            if name == "new_workbook":
                if self._values is not None:
                    raise ValueError("one explicit new or opened workbook per owned session is reviewed")
                expected = []
        elif name == "write_range":
            closed(args, {"range", "values"}, {"range", "values"})
            if self._values != [] or args["range"] != "A1":
                raise ValueError("write once at A1 after explicit blank new_workbook")
            expected = table(args["values"])
            args["values"] = expected
        elif name in {"read_range", "get_cell"}:
            if not self._values:
                raise ValueError("read requires an authored or admitted scalar table")
            if name == "read_range":
                closed(args, {"range"}, {"range"})
                if args["range"] != range_name(self._values):
                    raise ValueError("read exactly the bounded authored table rectangle")
            else:
                closed(args, {"cell"}, {"cell"})
                row, col = cell_position(args["cell"])
                if row >= len(self._values) or col >= len(self._values[0]):
                    raise ValueError("cell is outside the authored table rectangle")
        elif name in {"open_workbook", "save_workbook"}:
            closed(args, {"path"}, {"path"})
            filename = logical_name(args["path"])
            extension = Path(filename).suffix.lower()
            if name == "open_workbook":
                if self._values is not None or extension != ".xlsx" or filename not in self._staged:
                    raise ValueError("open once from an explicitly staged original scalar XLSX")
                data = self.workspace.read_private(filename, limit=MAX_BYTES)
                if data != self._staged[filename]:
                    raise ValueError("staged XLSX changed before native open")
                expected = inspect_xlsx(data)["values"]
            else:
                if extension not in {".xlsx", ".csv"} or not self._values or not self._verified:
                    raise ValueError("save new XLSX/CSV only after exact native scalar readback")
                output = filename
            args["path"] = str(self.workspace.path(filename))
        if output is not None and (self.workspace.path(output).exists() or (self.workspace.root / output).exists()):
            raise FileExistsError("output already exists; never overwrite or replay native mutations")
        return args, output, expected

    def call(self, name, arguments=None):
        with self._operation_lock:
            args, output, expected = self._prepare(name, arguments if arguments is not None else {})
            native = self.session.call(name, args)
            result = {"ok": not native.get("isError", False), "outcome": "completed", "native": native}
            if native.get("isError"):
                if name not in READ_ONLY:
                    self.session.invalidate("completed native mutation failed; workbook reuse revoked")
                return result
            try:
                if expected is not None:
                    self._values, self._verified = expected, False
                if name == "read_range":
                    payload = native_payload(native)
                    if payload.get("range") != range_name(self._values) or payload.get("sheet") != "Sheet1":
                        raise ValueError("native range or sheet changed")
                    same_values(payload.get("values"), self._values)
                    self._verified = True
                if name == "get_cell":
                    payload = native_payload(native)
                    row, col = cell_position(args["cell"])
                    value = self._values[row][col]
                    kind = "boolean" if isinstance(value, bool) else "text" if isinstance(value, str) else "number"
                    if payload.get("cell") != args["cell"] or payload.get("type") != kind:
                        raise ValueError("native cell address or scalar type changed")
                    same_values([[payload.get("value")]], [[value]])
                    if "formula" not in payload or any(
                        payload.get(key) is not None for key in ("formula", "hyperlink", "picture", "spill", "comment")
                    ):
                        raise ValueError("native cell contains a formula, link, media or unexpected annotation")
                if output is not None:
                    data = self.workspace.read_private(output, limit=MAX_BYTES)
                    result["admission"] = validate_export(data, Path(output).suffix.lower(), self._values)
                    result["published"] = self.workspace.publish_snapshot(output, data)
            except BaseException as exc:
                self.session.invalidate("native completed but exact scalar readback/admission/publication failed")
                unknown = NativeOutcomeUnknown("native completed but verification/publication failed; do not replay")
                unknown.native_result = native
                raise unknown from exc
            return result

    def close(self):
        with self._operation_lock:
            self.session.close()
