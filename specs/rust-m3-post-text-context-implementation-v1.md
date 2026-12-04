# M3.07.post-text-context — implementation v1

Attempt 1/14. Nested worktree rust/target/continuation-worktree. 4-041 is accepted for counters. Pinned reference specs/evidence/rust-m3-incomplete-counters/reference.json includes executed Original 2.3.2 tests, without a new Original run.

PT-R01. In the existing HTTP Chat logical V2-compatible profile (serve --tui-compat on --step-accounting logical), retry an incomplete stream after partial text without any tool activity using the original model input. Keep preceding settled conversation and selected prompt in order, omit failed partial and any synthetic continuation from this retry. Scope to the typed EOF/retry facts. Do not select by marker text or generic error.

PT-R02. Preserve durable partial Assistant as an errored message, distinct from the eventual successful Assistant; keep both visible in V2 history, stable identity/content/error after reopen. Failed content has finish error, error.type provider.invalid-output and no fabricated usage; success has finish stop. No Synthetic addition for this case. Model request projection and user-visible history are independently asserted.

PT-R03. Partial EOF then success: one logical step, two physical attempts, one scheduled retry. HTTP503 then partial EOF then success: one step, three physical attempts, two retry opportunities. One admission. Preserve allowance and settlement/callback behavior; no extra model send.

PT-R04. Keep existing accepted plain/native logical/physical wire behavior and tool-mediated continuation context. Limit this change to the compatible HTTP logical V2 path, no new flags, new endpoints or dependencies. WS and general retry classification stay in existing scope.

PT-R05. Process death mid-stream is a different fact: 4-062 retaining started V2 identity with no uncommitted partial/usage and a real restart notice must continue working. Do not conflate this with a stream EOF received by the running process.

Production ownership rust/cli/src/{agent.rs,agent/logical.rs,tui_api.rs} and narrow serve.rs bindings if needed; preserve prior projection and accounting members. Verify two actual loopback wire/HTTP+history variants, legacy incomplete/no-tool and settled tool cases, 4-062 and Cargo. Coordinator handles final evidence and closes only the level of parity actually verified.
