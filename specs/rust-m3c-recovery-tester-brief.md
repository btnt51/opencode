# Public recovery/retry adaptation subbrief v1.0 — M3C06/07

Normative requirements remain [public v1.2](rust-m3c-public-contract.md) and the
[public tester brief](rust-m3c-tester-brief.md), including inherited M3A/B limits.
This separate test deliverable owns only `rust/e2e/test_m3a_recovery.py` and
`rust/e2e/test_m3b_retry.py`. Read only owned tests and referenced public contracts;
no production, private reviews, implementation briefs, Git diffs, SQL or credentials.
Plan first; root approval precedes edits. Root owns native/Cargo/Bun runs; syntax
checks only. Freeze source-derived changes and SHA256 before validation.

The full62-method run finished58 passed,3 failed,1 error. Preserve all128-request,
32-promotion, retry, history, counter, idempotency and transport assertions.

1. `test_promotion_and_physical_request_budgets_survive_recovery`: distinguish
   initial `[root]`/afterStep0 from each later expected promotion. Match Session,
   original root and expected afterStep; retain exact batch IDs/order/no duplicates.
   Preserve recovery accounting through original request128 and95 committed tool
   pairs. Scope final failure limits to that root. An unconsumed wake may create a
   successor; script/hold it explicitly, prove distinct period/root, fresh counters
   and no further original-root request, then complete it before awaiting idle.
2. `test_promotion_budget_survives_recovery_and_rejects_user_thirty_three`:
   preserve original-root32 promoted inputs, recovered steps3 and LIMIT_EXCEEDED.
   Forbid user-33 promotion into that root and original-root step4. Its surviving
   wake may start distinct successor user-33: require initial afterStep0 promotion,
   single delivery and fresh step1, supply its response, then await idle. Do not
   require global pending/history exclusion after legitimate successor delivery.
3. `test_thirty_third_promotion_fails_before_physical_cap`: preserve held original
   snapshot logical steps32/physicalAttempts33. Require its matching LIMIT_EXCEEDED
   terminal, no further original-root attempt and no forbidden promotion. Request34
   may belong to a distinct successor: prove new period/root, initial promotion and
   fresh attempt counters, explicitly script its response. Keep exact original-root
   snapshot/attempt accounting; do not inspect successor lastExecution as the old
   root or impose a Session-wide33-request cap.
4. `test_recovery_notice_exact_history_array_limit`: keep exactly524288 accepted
   and524289 rejected. Overflow requires execution.failed/LIMIT_EXCEEDED, failed
   history with preserved counters, no appended notice, no provider request and
   inert later managed reopen. Do not accept period-only failure or relax bytes.
   Bound event waits and include captured public lifecycle records on failure.
   This unchanged observable requirement awaits a corrected compiled artifact.

Script and hold successor responses BEFORE releasing the original failure boundary;
work may start immediately. Inspect each request's public tool_choice and provide
valid responses for that fixture policy. Validate the original committed prefix/tool
pairs separately from the successor's one new input. Never count all Session
requests or read current lastExecution as an earlier root's counter.

Use bounded waits and complete process/waiter cleanup. No regeneration of committed
opaque profiles or old-producer binary dependency in routine tests. Return plan,
actual changed methods, syntax results and frozen hashes; no native runs.

## Accounting exposure clarification

Preserve M3A physical mode. Its public counter is `lastExecution.steps`:128 for
original budget root,3 for recovered promotion root,1 for overflow failure. Do not
require `physicalAttempts` or `attempt.started`; those are logical-mode additions.
Replace every M3A logical-attempt lookup, including period identification and
negative-bound checks, with real physical observations: matching root-start/
step-delta events, held running-history snapshots and provider requests. A successor
must have a distinct root/current period and fresh steps1. Use a step1 text delta
only for a response that emits text; a tool-only response exposes tool-completed
step1 after release. Avoid vacuous absence checks against unsupported events.

Original root identity/counters survive restart, but period identity changes;
identify its current recovered period from that process's matching root events.
M3B logical mode retains exact steps32/physicalAttempts33 and fresh successor
step1/physicalAttempt1 checks. Do not switch accounting mode to fit an assertion.

## Successor coverage and live-SSE clarification

For the physical promotion-budget successor, require exactly one initial promotion
with root/itemIDs `user-33`/`["user-33"]`, afterStep0 and its distinct successor
periodID. Keep all original-root snapshot/failure/budget/history assertions.

For the logical33rd-promotion case, do not require recovered startup attempt33
through SSE: subscription is live-only. Preserve held history steps32/physical33;
obtain the original current period from its post-subscription failure terminal.
Capture all events before admitting the final steer in one append-only collection,
including frames passed over by matching helpers. After successor completion and
settlement, use the same retained snapshot for all checks:

- An optionally captured startup attempt33 is the already-held request; permit it
  without requiring replay. Receipt after subscription/release is not a new call.
- Forbid original-root/current-period attempts beyond physicalAttempt33, and any
  such original-root attempt after its matching failure terminal in raw order.
- Forbid `steer-31` promotion into the original root/current period.
- Require exactly one initial successor promotion with root/itemIDs
  `steer-31`/`["steer-31"]`, afterStep0 and its distinct new periodID.

Do not drain/discard evidence separately for each negative predicate. Preserve
request counts, fresh successor counters, tool/history linkage and all limits.
