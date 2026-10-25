# Original GridCraft scalar shot-manifest contract

This independent candidate targets official GridCraft v0.11.1 at
`ac8da7d49cbeb4be6aa1ad5869f3d29fe2da8cd9`. Source licenses, release archive,
SHA256SUMS and the sole regular CLI member were freshly hashed without extracting
or executing a vendor binary locally. Latest v0.12.1 is observed, not substituted.
The new independent exact-source Linux CI remains the genuine qualification;
source review and synthetic peers cannot substitute for it.

## Original artifact and product policy

| Shot | Frames | Approved |
| --- | --- | --- |
| SH001 | 120 | true |
| SH002 | 80 | false |

Shot/header cells are text, frames are numbers and approvals are native booleans.
The independent frame-total oracle is 200; the case checks it without asking
GridCraft to calculate a formula. All formulas are disabled. This original example
is MIT; no vendor sample, workbook, art or font is used.

The official CLI starts with `mcp` only. The fixed source has no automation-root
flags. The adapter makes a new task-private cwd and rewrites approved basenames
into it. It never uses connect/in/sample, generic commands, formulas, network
functions, macros, external links, media or a user's running application. This
policy is not an operating system sandbox against a malicious vendor program.

Write one rectangular table at A1 after explicit blank new_workbook: at most
16x8 cells, safe ASCII text tokens, booleans or integral numbers within one
million. Numeric/date/formula strings, nonfinite/nonintegral values, nulls,
URLs, arbitrary ranges, additional properties and unknown tools are refused.
Exact native read_range values/types must match before save. get_cell confirms
text/number/boolean type and absence of formula/link/media. A mutation error or
failed verification invalidates reuse; incomplete operations are never replayed.

## Save, fresh-process reopen and interchange

The candidate executes ten native calls in its first child: new_workbook,
write_range, read_range, get_cell A2/B2/C2/C3, inspect_workbook, save_workbook XLSX
and save_workbook CSV. XLSX is the official native workbook save format for this
slice. Each output is a new file and is checked before the admitted bytes are
published with descriptor-relative no-follow/create-new semantics.

Core AssetSync publishes the XLSX as immutable revision 1, verifies its digest,
rejects a stale expected revision without changing head, and materializes the
same bytes beneath an owned consumer root. The revision manifest must not expose
process-local root paths. A second new child opens only that validated staged
XLSX and performs eight calls: open_workbook, read_range, get_cell A3/B3/C3,
inspect_workbook and save new XLSX/CSV. Input bytes remain unchanged. Regenerated
XLSX bytes may differ because package metadata can change; scalar values and
types must match exactly. Both CSV exports must match exact original bytes.

The case first reads only /proc/self/task/*/children to prove direct ownership,
then rechecks that ownership before each metadata read. Release is checked only
against the own-child set; a departed or reused foreign PID is never inspected.
The case proves each child by current-process parent PID, exact executable,
argv `[CLI,mcp]`, its unique private cwd and Linux process birth ticks. The two
identities must differ. It records metadata only after proving ownership and
checks release of each child and Core listener. It never binds or stops another
task's process. There is no GUI route. Windows native mutations fail closed when
POSIX no-follow/dir_fd support is unavailable.

## Independent file and readback oracles

Production admission and the separate fixed-case oracle use bounded ZIP/XML
readers. Formula nodes, defined names, macros, active/linked content, ambiguous
or external relationships, extra sheets, duplicate/unsafe members, non-UTF-8
XML, DTD/entities and out-of-context cells are refused. The workbook contains one
Sheet1 and a complete bounded rectangle. String/numeric/Boolean OOXML types must
match admitted values. No spreadsheet engine or general importer is implemented.

The independent case requires nine cells at A1:C3, original scalar values and
explicit shared-string/Boolean/numeric representation. It checks CSV bytes as:

```text
Shot,Frames,Approved\r\nSH001,120,TRUE\r\nSH002,80,FALSE\r\n
```

The official writer emits CRLF after every row, including the last. Booleans
become display text in CSV; a separate Python csv reader verifies every field.
There is no whitespace trimming, numeric tolerance relaxation, formula fallback
or claim of Excel native consumption, GUI acceptance or broad XLSX equivalence.

## Evidence and invocation

The packaged Skill has metadata.dcc-mcp.tools and four Boolean annotations. Core
public run_skill_script is used. Live paginated tools/list selects exactly one
bare or `__suffix` action name and refuses missing/ambiguous names. Attempts,
raw MCP results and native replies are saved before assertions. Primary errors
and independent cleanup errors remain separate. Missing/failed steps cannot
produce passed=true.

Required adapter-source-commit is the new independent forty-hex source head.
The report separately records official source/license/runtime pins and installed
versions. No release workflow, upload, publisher, shared Runtime/profile mutation,
account or GUI step exists. Root controls the private draft and six CI jobs.

```sh
python scripts/fetch_qualification_runtime.py --output runtime/gridcraft
python scripts/native_acceptance.py \
  --gridcraft-cli runtime/gridcraft/gridcraft-cli \
  --gridcraft-provenance runtime/gridcraft/provenance.json \
  --adapter-source-commit "$GITHUB_SHA" \
  --output evidence/native-gridcraft
```

The opt-in fetcher is Linux x86_64 only. It verifies exact tag/source,
license/NOTICE bytes, archive/sums hashes and one regular CLI member's size/hash
before create-new/no-follow extraction. The fetcher starts no vendor program.
The wheel includes no official binary/font. Root code is MIT OR Apache-2.0;
component/font terms and ArtCraft mark restrictions retain separate scope.
