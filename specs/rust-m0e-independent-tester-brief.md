# M0E independent-run corrections — public tester brief v1.9

Stable requirements M0E01–07; normative public contract v1.2 and v1.7/v1.8
fixture operations remain authoritative. Preserve ten cases/34 clauses, native
20 executable/14 blocked, deadlines and report/atomicity requirements.

M0E04: C03 synthetic original metadata is exactly `{"tag":"first"}`; retry
supplies `{"tag":"second"}`. Both acknowledgements and unique pending item
retain the original. C02 separately uses `{"tag":"first","nested":{"n":1}}`.
Check actual public HTTP admission/inbox payloads, without invented normalized
keys.

M0E03/06: baseline start/reopen readiness contains `{"ready":true}`. Native
start/reopen readiness is `{"event":"ready","protocol":"m2a/2"}`. Genuine
native passthrough fixtures retain native frames. Failed operations may retain
null response under existing error rules. Native replies are correlated
`{id,ok:true,result}` or `{id,ok:false,error}`.

Cleanup fixture forwards genuine close acknowledgement then exits nonzero:
the run fails without rewriting completed clauses. Operational fixture retains
completed replies before termination. Cleanup covers owned processes, streams
and disposable directories, including child-created temporary state. All cleanup
flags may be true while deliberately nonzero shutdown causes CLEANUP_FAILED.

M0E02 command remains valid and must succeed with four genuine lanes:
`bun --no-env-file rust/tools/benchmark-baseline.ts --baseline-root ABS --bun ABS --rust-bin ABS --host ABS --samples 1 --warmups 0 --output ABS`.
Preserve report fields, baseline identity/tree flag and separate target artifact
identity. Report sanitized stderr/category/exit on failure; do not accept exit1.

Ownership: dedicated M0E tests/fixtures and authorized M0B invocation adaptation.
No production inspection, introspection or edits. Return focused correction plan
first. Coordinator executes affected checks, full nine and retained M0B. Existing
profile provenance, arbitrary JSON normalization, raw SSE text/frames and error
prefix requirements remain unchanged.
