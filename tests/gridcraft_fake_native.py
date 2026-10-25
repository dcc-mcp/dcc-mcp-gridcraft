"""Explicit synthetic MCP peer; fixture success is never native qualification."""

import json
import sys
from pathlib import Path

from gridcraft_fixtures import VALUES, xlsx

values = None
schemas = {
    "new_workbook": {},
    "inspect_workbook": {},
    "write_range": {"range": {"type": "string"}, "values": {"type": "array"}},
    "read_range": {"range": {"type": "string"}},
    "get_cell": {"cell": {"type": "string"}},
    "open_workbook": {"path": {"type": "string"}},
    "save_workbook": {"path": {"type": "string"}},
    "execute_command": {"command": {"type": "string"}},
}
for line in sys.stdin:
    request = json.loads(line)
    if "id" not in request:
        continue
    method, params = request["method"], request.get("params", {})
    if method == "initialize":
        result = {
            "protocolVersion": params["protocolVersion"],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "gridcraft", "version": "inert-fixture"},
        }
    elif method == "tools/list":
        result = {
            "tools": [
                {
                    "name": name,
                    "description": "Synthetic Grid peer, not upstream",
                    "inputSchema": {"type": "object", "properties": props, "additionalProperties": False},
                }
                for name, props in schemas.items()
            ]
        }
    elif method == "tools/call":
        name, args = params["name"], params.get("arguments", {})
        payload = {"tool": name}
        if name == "new_workbook":
            values = []
        elif name == "write_range":
            values = args["values"]
        elif name == "read_range":
            payload = {"range": args["range"], "sheet": "Sheet1", "values": values}
        elif name == "get_cell":
            cell = args["cell"]
            value = values[int(cell[1:]) - 1][ord(cell[0]) - 65]
            kind = "boolean" if isinstance(value, bool) else "text" if isinstance(value, str) else "number"
            payload = {"cell": cell, "value": value, "type": kind, "formula": None}
        elif name == "open_workbook":
            values = VALUES
            payload["warnings"] = []
        elif name == "save_workbook":
            path = Path(args["path"])
            if path.suffix == ".xlsx":
                path.write_bytes(xlsx(values))
            else:
                path.write_bytes(
                    (
                        "\r\n".join(
                            ",".join("TRUE" if v is True else "FALSE" if v is False else str(v) for v in row)
                            for row in values
                        )
                        + "\r\n"
                    ).encode()
                )
        elif name == "inspect_workbook":
            payload = {"sheets": [{"name": "Sheet1"}], "names": []}
        result = {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": False}
    else:
        result = {}
    print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}), flush=True)
