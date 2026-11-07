# M2C status

2026-11-08 (Europe/Moscow): **native Rust/OpenRouter qualification passed**. Full M2 is not accepted; full M0 and the remaining V2 migration gates stay open.

The final profile ran model HTTP/SSE in Rust through authenticated serve, executed the real JS echo compatibility tool, persisted its linked result and continuation, and interrupted a streamed response. Model selection used the fresh cheapest eligible paid text/tool catalog entry: `mistralai/mistral-nemo`, with quoted input/output rates of $0.029/$0.03 per million tokens. These are catalog rates, not a statement of the exact billed amount.

Final credentialed evidence: `logs/m2c-openrouter-live-final.json`:

| Check | Result | Native requests | Completed JS tools |
|---|---|---:|---:|
| stream | pass | 1 | 0 |
| tool + continuation | pass | 2 | 1 |
| cancel | pass | 1 | 0 |

`native_rust_qualified:true`, `full_m2_qualified:false`. Final profile used four requests; including two earlier failures and one diagnostic, cumulative requests were seven. No automatic retry or model fallback occurred. Key and raw generated text/arguments were not logged.

## Deterministic verification

- Final 32-case smoke suite passed in 676.112s: `logs/m2c-tool-policy-e2e-final.log`.
- Final 56 affected native regressions passed in 605.553s (M2A 33, M2B 23): `logs/m2c-tool-policy-retained.log`.
- Unchanged 129 bridge/bootstrap cases are retained from the 185-case pass in 1757.733s: `logs/m2c-retained.log`. Later changes touched native agent provider/options and the harness, not those bridge paths.
- Selection/helper 51 tests passed in 45.33s: `logs/m2c-selection-tests.log`.
- Focused subsets were repeated during correction; they are not additional distinct cases.
- Rust fmt/check/all-target Clippy with warnings denied/test/release, strict harness and host typechecks, root Bun check 35/35, and workflow YAML parsing passed. Rust has zero built-in unit tests; behavior is tested through e2e.
- Final affected static reviews passed for SSE accounting, diagnostic visibility and phase tool policy. Remote CI is configured but was not run.

Summary/provenance: `logs/m2c-report.json`. Release SHA256: `4334f541761ce379531b84c23d48103a3067cb1de889cc3ae1a618217533fa57`.

## Contracts and correction history

Normative [base contract](rust-m2c-public-contract.md), [v1.2 operations](rust-m2c-public-addendum.md), [v1.3 SSE accounting](rust-m2c-sse-public-contract.md), [v1.4 diagnostics](rust-m2c-diagnostic-public-contract.md) and [v1.5 tool policies](rust-m2c-policy-public-contract.md). Implementation/tester brief pairs accompany each amendment; [public test operations](rust-m2c-public-test-operations.md) record the shared fixture expectations.

1. Initial one-request live run failed protocol validation. It is preserved in `logs/m2c-openrouter-live-initial.json`. The parser rejected OpenRouter's [documented final accounting frame](https://openrouter.ai/docs/api_reference/streaming). The fix permits one content-free matching-finish accounting frame with nonempty usage before DONE, while preserving strict output/error/bounds/deadline checks. Its 24-case suite and 56 affected regressions passed before another live run.
2. The post-accounting one-request run failed native execution (`logs/m2c-openrouter-live-post-accounting.json`). A single one-request diagnostic (`logs/m2c-openrouter-diagnostic.json`) observed LIMIT_EXCEEDED and one completed JS tool: autonomous tool selection consumed the text phase's one-step allowance.
3. Optional native tool policies now preserve default auto while the full profile uses none for stream/cancel and forced echo-once for tool/continuation. The stream-only diagnostic retains auto and never qualifies. The final four-request profile then passed all three checks.

## Limits

This remains an experimental isolated agent with one active execution, fixed echo and experimental HTTP wire. Existing V2 clients, broad plugin parity, data migration, native/Workerd runtime and platform delivery are not established here. Full M0 remains mandatory before accepting full M2.

Cleanup-unconfirmed and unknown/foreign diagnostic-event filtering received static review only. Cancellation proves local interruption and durable state, not upstream billing termination. Successful logs contain an existing nonfatal subprocess ResourceWarning and expected fixture connection-reset tracebacks. sdk_used:false describes model inference only; the JS compatibility host still uses its SDK.
