# 4-071 / M3.16.r03 — public tester brief v1.1

Return a plan before edits. Own `rust/e2e/tests/m3-overflow-durability/` in `rust/target/continuation-worktree`, including genuine plugin fixtures. Existing public durability fixtures may be reused. Use real production processes, isolated persistent profiles and loopback providers. Read only through public APIs and existing public test fixtures.

Use the established logical `serve` profiles with explicit OpenAI Responses or xAI Responses, instructions v2 and TUI compatibility. Bearer POST `/experimental/m2/command` accepts `session.create`, `session.prompt`, `session.awaitIdle`, `session.history` and `close`. GET `/api/experimental/session/:sid/log?follow=false` uses Basic Base64 of `opencode:<token>` and returns SSE. Use genuine hooks calling `ctx.session.get({sessionID})` to observe cumulative `tokens` and `cost`. The public log need not expose internal usage events.

- **DU-R01/02** — Establish prior completed history and capture a usage baseline. Reject a primary before output with context overflow, then complete automatic compaction and the resumed primary. Compare increments and the terminal operation figures. Check checkpoint and model provenance in history and the actual resumed request. Require a new completed answer after the admitted input.
- **DU-R03** — Close, await exit and reopen the same profile twice. Read existing receipts and observe totals during genuine preparation with unpriced or no-usage primary responses. Existing event identities and sequences, receipts, totals and replacement remain stable. Observe no new automatic compaction.
- **DU-R04** — Establish automatic completion, observe the checkpoint in its resumed primary, then emit partial output and hold without a finish. Kill only the owned process. Reopen with recovery and complete the primary with distinct usage. Preserve earlier completed message identities and receipts. Check one compaction contribution, one recovered completion contribution and no usage invented for the uncompleted attempt.
- **DU-R05** — Establish a usable window and totals, complete a settled failure with no reported usage and reopen. Check that the usable window and totals remain unchanged. The coordinator schedules this case after the applicable terminal settlement behavior is available.

For DU-R01/02 the compaction report may use this example.

```json
{"input_tokens":40,"output_tokens":8,"total_tokens":48,"input_tokens_details":{"cached_tokens":10,"cache_write_tokens":2},"output_tokens_details":{"reasoning_tokens":3},"cost":0.0125}
```

Expect `{"input":28,"output":5,"reasoning":3,"cache":{"read":10,"write":2}}`. Give the resumed primary a distinct report, for example input 20, output 6, cached 4, reasoning 2 and cost 0.002. Its contribution is input 16, output 4, reasoning 2 and cache read 4. With xAI a checkpoint-only replacement is valid. Identify resumed requests by order, operation and the actual replacement.

For DU-R01/02 the prior primary reports cost 0.001, the compaction 0.0125, and the resumed primary 0.002. Verify the three observable receipts and a genuine hook total of 0.0155 with numerical tolerance. Observe stability through repeated reads and reopening. Explicit zero contributes zero. A missing cost must not create a charge.

Run `python3 -m unittest discover -s e2e/tests/m3-overflow-durability -p 'test_*.py' -v` from nested `rust/` with the frozen Rust, Bun and bridge environment. Startup ≤30s, individual operation ≤20s, cleanup ≤10s, multi-reopen case ≤180s. Release holds during cleanup and await owned process exit before reopen.
