# Public retained adaptation subbrief v1.0 — M3C01–07

Normative requirements remain [public contract v1.2](rust-m3c-public-contract.md)
and the [public tester brief](rust-m3c-tester-brief.md). This is an operation and
coverage clarification, not changed requirements. Plan before edits.

Own only `rust/e2e/test_m2a_agent.py`, `test_m2b_http.py`, `test_m2e_inbox.py` and
`test_m2g_steering.py`. Read those owned harnesses and referenced public contracts;
never read production, implementation briefs, private reviews, diffs or status
ledgers. Root owns all native runs; syntax-check and freeze hashes after edits.
Use synthetic localhost providers, no credentials/external calls/SQL inspection.

Preserve unrelated limits, provider/tool behavior, atomicity, idempotency and
authentication. The preceding89-method run had61 passes,22 failures and6 errors.

## M2A — M3C01/03/04

Correlate JSONL responses by command ID; buffer every intervening event/reply and
preserve raw order. Root completion does not imply period settlement. This repairs
history/tool/UTF-8/protocol-error/history-limit cases without relaxing their payload,
request-count or bounds assertions.

Select matching root starts for interruption/shutdown. Default interrupt acknowledges
acceptance without requiring terminal first; await idle/settlement before final
history. Preserve discarded partial output, no late completion, cleanup bounds
and restart history. Admit-only resume returns after settlement: retain earlier
execution events. Preserve cross-Session identity conflicts while accounting for
queued execution and delayed resume responses.

## M2B — M3C04/06

Distinct-Session prompt at capacity is accepted queued work: account for its input
through later provider/history checks, preserving disconnect durability, duplicate
inertness and explicit interruption. Signal/disconnect SSE tests select matching
root starts. Echo continuation validates period events separately: consistent
nonempty periodID, initial promotion, unchanged tool/text payloads, step numbers,
linkage and exactly one root terminal. Consume settlement before asserting quiet.
Period events need no itemID. Authentication/routes/body/frame limits stay unchanged.

## M2E — M3C04/05/07

For pending-slot release and FIFO/restart tests needing exactly one delivery, use
bounded drain maxItems1; resume now drains until settlement. Do not poll
lastExecution for an earlier root after subsequent roots replace it. Preserve
exact FIFO, capacity and restart assertions. Failed resume returns PROVIDER_FAILED;
require failed-root history and untouched later input. Await idle after interruption
before final history, preserving queued input and no subsequent delivery.

Repeated cancellation of the same tombstone must succeed. Preserve this existing
expectation, tombstone inertness and cross-Session conflicts; do not relax it.

## M2G — M3C02/03/04/06/07

Select SSE events by exact identity. Distinguish initial afterStep0 promotion from
later batches in echo-once,32-total promotions and allowance-reset tests. Preserve
exact later batch, physical counts and complete tool pair before later promotion.

A surviving steer wake after ordinary failure starts a successor: preserve original
failed root/period, prohibit promotion into that root, then require distinct successor,
single delivery/request and completion/idle. To keep demoted queued input parked,
start the first root with steer scope. Input owners may consume queues at idle.
Idle steer-batch tests use acknowledged steer wake; release held provider responses
before awaiting resume settlement. Preserve exact batch contents and priority.

Establish idle before idle whole-batch/history rejection. Preserve rejection before
admission or update-to-steer mutation, unchanged state and no caused events/provider.
Failed resume may emit a matching failed period pair; prohibit root delivery,
promotion/provider and require unchanged messages/inbox/lastExecution rather than
forbidding all period events. Preserve separate active-frontier atomic rejection.

Use bounded waits, retain all captured records and complete process/waiter cleanup.
Report source-derived changed methods, syntax results and frozen hashes, not intent.

Steering follow-up operation details are captured in the narrower
[public correction subbrief v1.1](rust-m3c-steering-tester-brief.md).
