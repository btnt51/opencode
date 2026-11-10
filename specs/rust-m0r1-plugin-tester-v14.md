# Public tester brief v1.4 — M0-R1-CLI-PLUGIN

Read existing public contracts/annexes and `rust-m0r1-plugin-public-v14.md`, whose
explicit amendments take precedence. R1P01–08: identity; offline frozen fixtures;
configuration; settled inventory/loading; transitions; failures; evidence/cleanup;
bounded independent qualification.

Return the test plan first. Own only
`rust/e2e/tests/cli-plugin/{test_public_report.py,semantics.py,test_semantics.py}`.
Do not inspect application/producer sources, private evidence or qualification
programs. Root executes every command. Use standard-library data processing and
public fixture/report/binding artifacts only.

Require 36 ordered cases, 65 ordered plugin captures, 17 separately recorded
server launches and preparation before all 33 inventory captures.

- New CLI config created by TUI admission contains
  `$schema:"https://opencode.ai/v2/cli.json"` and the admitted plugin. Repeated
  admission is idempotent; existing unrelated values/comments remain preserved.
- List columns use maximum header/data widths, two-space separators and LF-only
  output with final LF. Substantial ID padding with VERSION `-` is valid;
  empty/misaligned versions remain invalid.
- Failed-definition F has an ordinary successful list row: ID `-`, VERSION `-`,
  SOURCE exact frozen target. Selected check prints exactly
  `Server\n  TARGET (check failed)\n`, exit 1, empty stderr.
- Require successful, correctly ordered readiness evidence for every inventory
  capture. Missing, late, unsuccessful, wrong-location or contradictory evidence
  fails. Empty inventory alone never proves readiness.
- Case physical cleanup generations equal reported case-scoped generations;
  shared generations equal reported null-scoped generations. All namespace
  mappings have physical proof. Preserve mandatory CLI/run-Git/server/control
  identity relationships; auxiliary cleanup alone does not require a namespace
  mapping. Exact path joins remain mandatory.
- Independently discovered extras stay in a separately bound all-discovered
  physical audit, without modifying exact raw-report/proof projections.
  Data tests do not independently prove execution or physical absence.

Retain existing digest, semantic, cardinality, configuration, error and cleanup
guards. Add positive examples and meaningful negative mutations for schema
creation, padded `-` rows, missing-version failures, preparation order/content,
mandatory mappings, lifetime cleanup and exact joins. Expected behavior comes
from the contract and frozen inputs, never saved runtime output.

Public API remains `validate_semantics(manifest:dict,report:dict)->None`, raising
`AssertionError` for mismatch. Four mandatory environment inputs remain unchanged.
Root runs from `rust/e2e`:

`python3 -m unittest discover -s tests/cli-plugin -p 'test_*.py'`

Missing inputs fail; full saved-evidence validation and final review are required.
Historical unaccepted captures cannot qualify retroactively. This is settled
reference behavior only; cold startup, native Rust and full CLI/M0 remain open.

Paired v1.4 amendment: the public annex specifies the bound all-discovered
physical artifact. Implementation/root emits it; tester checks its schema,
digests, references and set relationships with meaningful negatives. Root
independently attests actual observation and physical absence.

HTTP identity clarification v1.4: each HttpPreparation belongs to its actual case
controller. In CaseProof.processes require exactly one role:control mapping whose
host equals CaseProof.controller_host by full PID/start identity. Operation
process_identity equals that mapping's namespace generation. Other control
mappings are permitted. HTTP preparation creates no extra process mapping.

Boundary clarification v1.4, R1P04/R1P07: apply the narrow absent-to-canonical
server/dual marker exception in the public annex only after complete successful
matching inventory preparation. Keep configuration/unaffected-file continuity,
TUI absence and existing markers strict. Cover the annex's positive/negative
boundary examples. Schemas, scope and 36/65 remain unchanged.

Initial-boundary clarification v1.4, R1P04/R1P07: treat frozen initial state as
predecessor of first before-snapshot. Apply the public annex's SAME narrow marker
activation exception only with successful matching first-inventory preparation.
Every frozen input/config mode and byte stays protected. Preserve all adjacent
boundary, integrity, command-effect and observation guards. No production change.

Full-record continuity clarification v1.4, R1P04/R1P07: identical files means equal
snapshot records (path, mode, bytes and SHA). Reject mode-only adjacent changes
to configuration and present markers, with or without legitimate marker activation.
During allowed absent-to-canonical activation every unaffected record stays equal.
No fixed creation mode is introduced for a new marker. Keep the valid activation
positive and add mode-only negatives; all other guards and schemas stay unchanged.
