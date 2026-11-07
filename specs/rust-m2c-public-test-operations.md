# Public tester operation guide RUST-M2C v1.2

Analyst audit: both briefs and public contract/addendum agree. No requirement change. Keep direct native defaults distinct from the configured qualification harness.

| Invocation/fixture sequence | Expected observation |
|---|---|
| Harness first request HTTP500/503 | blocked/provider unavailable, stream steps1, total1, no later check |
| Harness stream succeeds then tool HTTP500 | stream pass1, tool blocked1, total2, no cancel |
| Harness stream succeeds then plain success claim | tool fail/tool evidence missing, total2, no cancel |
| Harness stream, echo call, nonempty continuation, held cancel delta | all pass, steps1/2/1, total4, exit0, fixture qualification false |
| Harness first malformed/incomplete SSE | fail/provider protocol incompatibility, total1, stop |
| Observed request then executable loss before final accounting | unsuccessful qualification, affected steps/total null, stop |
| Direct native without cap | provider routing object absent |
| Direct native cap1.25,2.5 | exact routing prompt1.25/completion2.5/request0 |
| Harness selected prices1e-6/2e-6 per token | routing object present, caps1/2 per million |

Harness always applies selected price caps. A successful stream advances to the tool check, so one supplied successful response cannot produce a one-request overall success. Supply all responses explicitly and assert aggregate counts.

Fragmented Unicode: JSON encode with ensure_ascii=False, then UTF-8 encode and verify multibyte character bytes exist before splitting them. Default JSON escaping emits ASCII unicode escapes, not multibyte bytes.

Positive cancellation: emit nonempty text and hold the body without finish/DONE; require success. Separate no-text completion case expects unavailable opportunity. Do not allow blocked status to stand in for the positive case.

PID wrapper must be self-contained: properly quote/embed absolute binary/PID-file paths, or read a test-owned adjacent configuration addressed by a known path. Record own PID then exec the real binary forwarding args. Arbitrary custom env passthrough is not promised. Signal only the recorded PID after provider request; SIGTERM is an available public lifecycle signal. No private descendant discovery.

Run absolute harness path from temporary cwd with synthetic environment and absolute binary/Bun/host paths. Keep generated wrappers/configuration test-owned and remove them afterward.

Use Bun's operator option `--no-env-file` before the script path in fixture invocations. Set the key explicitly to the synthetic value or an empty string; do not inherit operator credentials in a missing-key test.

Deadline fixture: record the first provider request's monotonic timestamp and assert harness termination within45s plus10s cleanup and a small scheduling allowance (2s). Keep the outer180s watchdog as a separate guard. Setup can consume check budget, so no minimum duration is required.

Direct max-steps1 test: return a valid echo call, expect LIMIT_EXCEEDED and one provider request, no continuation. Retain explicit static-review-only disclosure for safely uninjectable cleanup-unconfirmed.

Process-loss classification: after admission, EOF/reset/service failure without an observed public terminal event does not establish an execution failure. If final history is unavailable, expect blocked/request accounting unconfirmed, null affected and total counts, no qualification or later check. An actually observed execution.failed event may retain its primary classification. Hold the fixture provider response pending while signaling the recorded PID; do not first inject an independent provider error.
