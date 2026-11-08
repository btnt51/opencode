# M0E bootstrap correction — implementation addendum v1.2

Same normative public contract v1.1; supplements paired v1.1 briefs.
Affected M0E01/03/06, other requirements unchanged. Harness ownership only:
run-session-corpus.ts, session-corpus/** and previously assigned benchmark tools.
No application/dependency/test/generated-client edits.

M0E01: Source-returning onLoad interception changes native loaders and shadows
actual CLI Solid transforms. Preserve native loaders/import attributes/assets.
Runtime onResolve evidence may record genuine requested native resolutions only
when corroborated by successful actual initialization. It does not independently
prove evaluation of every linked module. Preserve strict pin/tree/runtime guards.
Canonicalize/hash entrypoints and actual transitive workspace paths; verify pinned
bytes. Cover aliases, relative/absolute paths and file URLs using request plus
resolved ownership. Reject escaped aliases, never redirect to clean paths.
Suppress recursive resolver callbacks from independently contributing evidence.
Preserve real resolution directory/import conditions/kind. Bun.resolveSync with
importer dirname alone does not prove arbitrary import-kind compatibility;
returning onResolve results can bypass later hooks because Bun hooks do not chain.
Establish compatibility for actual pinned graph, not arbitrary plugin claims.
No static scan, synthesized exports, source replacement or baseline fallback.

M0E03: Real assembled HTTP handler and actual SDK/CLI graph must initialize
before readiness. Rust-only probe makes no baseline Session admissions.
M0E06: Missing/unverifiable evidence or initial readiness failure is preflight:
exit1, existing sanitized category, empty stdout, preserved output; deadlines and
cleanup remain required. Evidence file alone never proves readiness.

Delivery: first clean C01 with real admissions; escaped-root rejection;
admission-free Rust-only probing; genuine CLI initialization; full corpus/checks.
Runtime verification must establish Bun1.4.2 import compatibility before claims.
