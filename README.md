# DCC-MCP GridCraft

Independent candidate adapter for the official GridCraft headless MCP engine.
It reuses public Core lifecycle, Skills and AssetSync, and the official Python
MCP SDK. It does not implement a spreadsheet engine or depend on paused Craft.

The first slice is an original shot manifest with text Shot IDs, numeric frame
counts and Boolean approval cells. Create once, write a small scalar table at
A1, verify exact native readback, save new XLSX/CSV, then reopen that admitted
XLSX in a fresh process and export the same values and types. All formulas,
generic commands, macros, links, media and external data are disabled.
This is not Excel compatibility, native Excel consumer or GUI qualification.

```sh
python -m pip install .
dcc-mcp-gridcraft info
dcc-mcp-gridcraft doctor --cli /approved/gridcraft-cli
dcc-mcp-gridcraft serve --cli /approved/gridcraft-cli --workspace /owned/empty
```

Doctor only locates a CLI; it does not claim a handshake. Serve needs an existing
owned root, makes a private workspace, and initializes exactly one headless
native child. Runtime/Creator can discover the `gridcraft` adapter entry point
and packaged `gridcraft-core` Skill. Load the Skill and discover live action
names; `native_tools`, `native_describe` and `native_call` are typed public Core
routes. Logical basenames are staged/operator-selected, never arbitrary paths.
GridCraft v0.11.1 has **no** automation-root CLI flags. The adapter passes only
`mcp`; its narrow file policy is not an operating system security sandbox.
This initial POSIX publication profile rejects Windows native mutations.

The wheel contains Python and Skill source only. Configure an independently
approved official CLI using `cli`, GRIDCRAFT_CLI, PATH, or a bounded read-only
Launcher location hint. No updater, installer or shared Runtime mutation is
performed. Select one provider in a future profile; don't auto-uninstall Craft.
No release workflow/publisher/package upload is included.

See [native contract](docs/native-contract.md), [runtime/source receipt](docs/runtime-qualification.json)
and [NOTICE](NOTICE) for exact qualifications and license scope. Official code
is MIT OR Apache-2.0; optional font/component terms and ArtCraft marks retain
separate restrictions. This is not a blanket redistribution grant.

Local fixtures are inert protocol peers and small authored OOXML. Genuine
vendor qualification remains a separate root-controlled Linux CI job on this
independent source head. Newer upstream releases are observations until qualified.
