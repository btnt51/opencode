# Public tester brief v2 — M0.33.r01 / 1-011

PI01–PI06. Return a plan first. Own only `/home/btnt51/ai/opencode/rust/e2e/tests/protocol-inventory/`. Implement a small pure artifact validator and tests. Read only the supplied public contract/oracle/candidate/approved projections. No production/private producer, other fixtures, introspection, application imports or runtime calls.

- PI01: Exactly20 unique canonical protocols:19 native and ai-sdk delegated bridge, matching the frozen public contract/oracle. Check wire identity/exposure metadata.
- PI02: Both compatible aliases and all three variants match exactly. Reject compatible responses mapped to OpenAIResponses or variants promoted to new canonical protocols.
- PI03: Exactly220 unique protocol/facet cells. Validate status, derivation, facts, conditions, evidence, inheritance and owner against the independent oracle. Conditional needs conditions; unsupported needs reason/evidence; unresolved needs matching question/owner. Reject dangling/cyclic inheritance. Missing protocol methods do not make transport-owned EOF/cancel unsupported.
- PI04: Exactly43 provider bindings and23 media handoffs by ID. Preserve media-only/mixed/no-LLM dispositions; do not invent LLM matrices for media routes.
- PI05: Source evidence remains K, no wire/runtime qualification. Import/exposure strings are metadata only, never imported.
- PI06: Export `validate_inventory(document: object, public_oracle: object) -> dict`, returning structured PASS/FAIL without exceptions/tracebacks on malformed data. Result/CLI schemas are in the public contract.

Test a valid frozen example and meaningful mutations: missing local protocol/bridge, duplicate/unknown IDs, wrong alias, collapsed variant, media-as-LLM, missing provider/facet, missing conditional/unsupported/unresolved justification, dangling/cyclic references, baseline/hash mismatch, K-to-N or parent promotion. Tests target the exported validator; CLI tests execute the real owned CLI. Do not derive expected semantics from candidate or private source; oracle freezes after independent review.

Run `python3 -m unittest discover -p 'test_*.py'` from the owned directory. Explicit Python AST parsing and CLI validation required. CLI runs from `/home/btnt51/ai/opencode/rust/e2e`: `python3 tests/protocol-inventory/validate.py --input ABSOLUTE_PUBLICATION_JSON --oracle ABSOLUTE_PUBLIC_ORACLE_JSON`. No Bun/cloud/Original execution. First failed required gate stops; report actual results.

Use manifest decode/hash-only arrays and declared formats. Byte-hash every declared input; hash-only never decoded. Join IDs/cell keys, not positions; empty pointer means whole document. Do not invent ordering/nonempty/substring constraints. No generic test/capture framework or edits outside owned paths.
