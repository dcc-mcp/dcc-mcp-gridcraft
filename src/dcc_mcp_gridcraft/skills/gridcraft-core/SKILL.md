---
name: gridcraft-core
description: Author and round-trip one bounded formula-free GridCraft shot table through the official headless MCP engine.
compatibility: Python 3.10+; official MCP SDK; approved DCC-MCP Runtime
metadata:
  dcc-mcp:
    dcc: gridcraft
    version: "0.1.0.dev0"
    tools: tools.yaml
    layer: application
    requires_in_process: true
---

# GridCraft scalar shot manifest

Load this Skill in the selected independent GridCraft service. The service owns
one new headless CLI session and private workspace. It never connects a desktop.
Use native_tools and native_describe, then native_call with {name, arguments}.
Installed schemas do not grant additional operations. Generic execute, formulas,
network functions, macros, media, external links and arbitrary paths are disabled.

Call new_workbook with {} and write_range once at A1 with a rectangular table of
at most 16 rows and 8 columns. Values are safe ASCII text tokens, booleans and
bounded integral numbers. Text containing formula prefixes, dates, percentages,
URLs or coercible TRUE/FALSE is outside this initial profile. Read the exact
rectangle with read_range before save; get_cell verifies original scalar types.
Save_workbook requires a fresh logical basename ending .xlsx or .csv. Every
output is independently checked against the authored table before publishing the
same admitted bytes. Do not retry an unknown mutation or partial native failure.

A second owned service can open an operator-staged original passive .xlsx via
input_paths, read the same exact rectangle, then export new .xlsx/.csv. Only one
blank creation or staged open per session is reviewed. No source is overwritten.
GridCraft v0.11.1 has no automation-root flags: the adapter passes only mcp and
rewrites approved names into its private cwd. This policy is not an OS sandbox.
POSIX descriptor-relative no-follow publication is required for mutations;
Windows discovery works but this candidate refuses Windows native mutations.

Run real native qualification in isolated Linux CI with the audited source,
license and CLI pins. Synthetic local peers and source review are not vendor or
GUI acceptance. One Runtime profile must select one provider per product; this
package does not install or modify shared profiles.
