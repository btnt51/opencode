# Public tester brief RUST-M2C v1.4 — diagnostic visibility

Read [public amendment M2C-09](rust-m2c-diagnostic-public-contract.md) and prior public contracts/guide. Return focused plan first. Own only rust/e2e/test_m2c_live.py and fixtures/m2c/**. Public compiled CLI/HTTP/SSE, temporary data, synthetic key, local fixture only. No production reads/search/introspection, external calls or dotenv. No runtime execution by tester; syntax checks allowed.

Verify --run --stream-only stops after exactly one stream check/request, even successful stream (exit0/pass, qualificationfalse). Failure preserves existing statuses/counts and stops. Plan+stream-only, duplicates and flag without run fail before network. Full default still has three checks/four requests.

Verify required additive profile/native_error_code/tool_calls_completed fields. Actual public PROVIDER_PROTOCOL and LIMIT_EXCEEDED failures retain exact allowlisted codes from matching events. A valid JS echo under the diagnostic's one-step bound completes once then LIMIT_EXCEEDED without another request; report count1. No completion count0; passing check code null. Missing/unknown/unobserved codes null. Never expose content/args/secret or infer code from exceptions.

Keep existing redaction/accounting/cleanup/timing/fullprofile tests unchanged in intent. Run from rust with existing env: PYTHONPATH=e2e python3 -m unittest test_m2c_live. Coordinator executes runtime/paid profiles only after review. No production test hooks needed; matching-filter properties not safely injectable via public compiled CLI may receive static review with explicit limitation.
