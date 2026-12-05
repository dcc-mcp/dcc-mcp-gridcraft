# Immutable GridCraft source receipts

These files were read with the preinstalled gh CLI at storytold/gridcraft commit
ac8da7d49cbeb4be6aa1ad5869f3d29fe2da8cd9 (v0.11.1). JSON receipts bind exact
paths, bytes, hashes and immutable URLs. They are source material, not runtime
dependencies. No official binary, application or font is in this adapter.

Root code is MIT OR Apache-2.0. NOTICE and ATTRIBUTION.md retain optional
craft-fonts OFL-1.1 terms, component conditions and ArtCraft mark exclusions.

The MCP parser accepts connect/in/sample options, without automation-root flags;
the adapter supplies mcp alone. tools.rs defines the seven reviewed tools in the
native contract. cmd/inspect.rs returns read_range as range/sheet/values;
get_cell includes cell/value/type/formula and style/comment/hyperlink fields.
XLSX uses shared strings for text, b for booleans and n/default for numbers.
csv.rs emits CRLF after every row, including the last. v0.12.1 is observed only.

See ../runtime-qualification.json for fresh source/license/archive/CLI receipts.
The official archive was downloaded into task-owned temporary storage and the
sole regular CLI member streamed for hashing, never extracted, installed or
executed locally. Independent exact-source Linux CI must revalidate and run the
actual native qualification. The native contract states its limits explicitly.
