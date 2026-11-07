# Public tester brief M2B v1.1

Apply [public v1.1 addendum](rust-m2b-public-addendum.md) and include its exact body-boundary retry cases. All original M2B-01..08 requirements remain.

Read normative [M2B public appendix](rust-m2b-public-contract.md), [M2A v1.1](rust-m2a-public-contract.md) and [M2A v1.2](rust-m2a-public-addendum.md). Do not read implementation brief or production source, inspect internals or use private helpers. Return test plan before writing.

M2B-01: validate CLI/env, loopback/port readiness, startup failures, ignored stdin. M2B-02: auth before body/routes, status/envelope/media/query/method errors, chunked bodies and malformed/oversized/slow request recovery. M2B-03: durable create/admit/history/resume/idempotency/global busy and concurrent repeated transport IDs. M2B-04: subscribe/connected then prompt, ordered exact execution SSE, fixed JS echo/provider continuation and one terminal event. Don't assume HTTP response receipt precedes SSE on another socket. M2B-05: command/SSE disconnect leaves admitted work running; explicit interrupt/idle behavior. M2B-06: close/signals <=10s with SSE open, restart preserves committed history/no replay. M2B-07: subscriber bounds and responsiveness with idle/nonreading clients; don't require exact TCP saturation/RSS. M2B-08: /api routes unknown, existing regressions retained.

Example: create s; consume connected; prompt i text hello; collect terminal event and history. Admit-only resume:false produces no provider traffic before explicit resume. Same-session item retry ignores malformed/missing replacement text/resume.

Own ONLY rust/e2e/test_m2b_http.py and rust/e2e/fixtures/m2b/**. Use Python stdlib/tempdirs/synthetic tokens+keys/local deterministic HTTP; no external requests/user DB/.env. Env absolute OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST; set synthetic OPENCODE_RUST_HTTP_TOKEN per server and clean sockets/subprocesses. Run from rust: `PYTHONPATH=e2e python3 -m unittest test_m2b_http`. Coordinator builds and runs retained suites. No new test dependencies.
