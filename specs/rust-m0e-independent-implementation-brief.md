# M0E independent-run corrections — implementation brief v1.9

Stable requirements M0E01–07; public contract v1.2 and paired v1.7/v1.8
operations remain authoritative. Preserve ten cases/34 clauses, native
20 executable/14 blocked, source guards, 75-second operation bounds and four
genuine benchmark lanes. The independent run passed 4/9 tests; separate baseline
34/34 and native 20/20 supported results do not replace that suite.

Tester corrections: C03 original metadata is exactly `{tag:"first"}`, unlike
C02 nested metadata. Baseline readiness is `{ready:true}`; native readiness is
`{event:"ready",protocol:"m2a/2"}`, including native passthrough fixtures.

M0E02: reproduce the valid absolute-root benchmark command with samples 1 and
warmups 0 once, capturing sanitized lane/category/exit/stderr. Diagnose before
fixing: generic lane failures currently discard collected stderr. Preserve actual
SDK/CLI/HTTP/bridge execution, provenance guards and delayed bridge exchanges.
No guessed loader or transport workaround.

M0E03/06: owned subprocess environments omit TMPDIR/TMP/TEMP, allowing bridge
temporary directories outside disposable state. Set all three to an existing
directory inside per-run state for corpus and benchmark children. Preserve
reopen state. Audit forced-termination descendant cleanup before recursive
removal and reporting temp_removed. No application-host changes.

Implementer owns only assigned corpus/benchmark tools in the continuation
worktree. Tester owns dedicated M0E tests/fixtures and authorized M0B invocation
adaptation. Preserve other work and frozen artifacts; no SDK/native/host/guard
edits. Require affected checks, full independent nine tests, retained M0B,
canonical checks and review. Benchmark and cleanup remain unqualified until
actual evidence passes.
