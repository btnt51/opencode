# M3C Public Contract — v1.2

This contract defines **M3C01–07**. M3A v1.3, M3B v1.3 and referenced public contracts govern unrelated behavior. Changes below supersede earlier experimental command semantics.

## 1. Public Rust API — M3C01–03

Import from `opencode_rust::session_execution`.

```rust
pub type CallbackFuture<T> =
    Pin<Box<dyn Future<Output = T> + Send + 'static>>;
```

`E: Clone + Send + Sync + 'static`.

Public types:

```text
Scope = Input | Steer
Reason = User | Inactivity | Shutdown
Outcome<E> = Succeeded | Failed(E) | Interrupted(Reason)

InterruptOptions {
    await_settlement: bool
}

DrainRequest {
    session_id: String,
    force: bool,
    scope: Scope,
    cancel: CancelSignal
}

Hooks<E> {
    started: Arc<dyn Fn(String) -> CallbackFuture<()> + Send + Sync>,
    drain: Arc<dyn Fn(DrainRequest) -> CallbackFuture<Result<(), E>>
               + Send + Sync>,
    settled: Arc<dyn Fn(String, Outcome<E>) -> CallbackFuture<()>
                 + Send + Sync>
}
```

`Scope` and `Reason` are Copy/Clone/Debug/PartialEq/Eq. `Outcome<E>` supports Clone and conditional Debug/PartialEq/Eq without losing error variants or fields. `Hooks<E>` is cloneable.

Public operations:

```text
Coordinator::<E>::new(Hooks<E>) -> Coordinator<E>

async run(&self, key: &str) -> Outcome<E>
async wake(&self, key: &str, scope: Scope)
async interrupt(&self, key: &str, reason: Reason,
                options: InterruptOptions) -> bool
async await_idle(&self, key: &str)
async active(&self) -> BTreeSet<String>
async is_active(&self, key: &str) -> bool
```

`Coordinator<E>` is Clone+Send+Sync. Clones share ownership and outcomes. Keys are copied; this capacity-neutral API does not consult Session storage.

Construction may occur outside a runtime and registers no work. Poll operations within an entered Tokio runtime with its time driver enabled. Returned operation futures are Send. The runtime must remain alive until owned work settles; runtime destruction is not graceful shutdown.

An unpolled operation future registers no intent. Polling alone does not prove registration if the operation has not reached acceptance. Once registered, dropping its waiter never cancels ownership or registered execution intent.

`CancelSignal` is Clone/Send/Sync and exposes:

```text
async cancelled(&self)
is_cancelled(&self) -> bool
```

CancelSignal is a read-only, monotonic cancellation signal associated with its originating period. Its guarantees continue for every retained clone after period settlement and after coordinator handles are dropped. Normal success or ordinary failure leaves an uncancelled signal false; completion and object lifetime changes do not imply cancellation. `cancelled()` completes only when that same signal's `is_cancelled()` is true. Once true, it remains true and subsequent `cancelled()` calls complete. A later period for the same key has an independent signal. Dropping a `cancelled()` waiting future has no effect on the signal.

A period invokes `started` once, serialized drains, then `settled` once. Startup and settlement are not cancelled. Drain callbacks cooperate with cancellation and finish cleanup before returning. Accepted interruption selects `Interrupted(reason)`; otherwise a drain error selects `Failed(E)`. Typed errors are cloned unchanged to joiners and settlement. Operational errors belong in `E`; callback panics are outside the supported contract.

Dropping coordinator handles does not cancel owned work.

## 2. Joining, wakes and waiting — M3C01–03

Idle run starts `force=true/Input`. Another run joins the existing period without changing scope or recording a wake. A stopping period refuses joining: the caller awaits settlement, ignores that outcome, then runs again.

Idle wake starts `force=false` with its requested scope. Active wakes coalesce; Input subsumes Steer. Successful drains recheck recorded wakes before settlement. Wakes surviving failure cleanup or arriving after the final check start a successor after settlement. Same-key drains never run concurrently.

Ownership includes startup, cleanup and settlement. Joiners receive their joined period's outcome after settlement, even when a successor remains active.

Interrupt returns true when it newly accepts interruption of a running/startup owner. It clears previously recorded wakes and signals cancellation without waiting for cleanup. Fresh cleanup-time wakes remain eligible for successor work. Repeated interruption returns false.

During settlement, interruption returns false, clears recorded wakes and preserves the selected outcome.

`await_settlement:true` waits for the period captured by that invocation, including when interruption returns false. It does not follow successors. `await_idle` ignores outcomes, follows successors and never starts execution.

## 3. Native commands and versions — M3C04

JSONL readiness becomes `m2a/2`; HTTP readiness and SSE `connected` become `m2b/2`. Authenticated `/experimental/m2/command` and `/experimental/m2/events` routes remain. Existing envelope, identifier, body and authentication rules apply.

| Command | Additional fields | Successful result |
| --- | --- | --- |
| `session.resume` | none | `null`, after joined settlement |
| `session.wake` | `scope?: "input"\|"steer"`; default input | `null`, after intent registration |
| `session.awaitIdle` | none | `null`, after native ownership becomes idle |
| `session.execution.active` | no Session ID required | sorted Session-ID array |
| `session.execution.isActive` | `sessionID` | boolean |
| `session.interrupt` | `resume?: boolean`, `awaitSettlement?: boolean`; default false | `{interrupted:boolean}` |

Other commands retain required Session identities. Invalid supplied option types/values produce INVALID_REQUEST; unknown Sessions produce NOT_FOUND.

Resume propagates the joined period's existing error code on failure. Interrupted resume returns INTERRUPTED, mapped to HTTP409. Success is HTTP200. AwaitIdle succeeds independently of execution outcome.

`session.prompt` retains admission result `{sessionID,itemID}` but admits **steer** delivery by default, then records an input wake unless `resume:false`. Admission is durable before success. Same-Session item retries remain inert and preserve the first payload/delivery/resume choice.

`session.enqueue` remains queued admission without a wake. It creates no execution intent. Already owned input-scoped work may consume queued input at a later idle delivery boundary. Queue items remain ineligible at mid-root steer boundaries.

`session.steer` and changing an inbox item to steer record steer-scoped wakes. Interrupt-with-resume records a steer-scoped wake only when eligible retained steering work exists; queued input alone does not cause resumption.

## 4. Roots and period events — M3C04

A selected busy period emits:

```text
execution.period.started {
  event, sessionID, periodID
}

execution.period.settled {
  event, sessionID, periodID,
  outcome: "succeeded"|"failed"|"interrupted",
  code: null|ERROR_CODE,
  reason: null|"user"|"inactivity"|"shutdown"
}
```

`periodID` is a nonempty opaque process-local identifier, new for successors and restarted periods. Failure carries code/null reason; interruption carries reason/null code; success carries both null.

Selected per-root execution/attempt/retry/text/tool/promotion events gain periodID. Root accounting remains per root; completion does not imply Session idle. History `lastExecution` remains per-root with inherited physical/logical fields.

Forced resume without eligible inbox input executes from committed history without synthetic user admission. This includes empty history under valid configuration: it reaches a normal model span. Such roots use `itemID:null`, begin fresh root counters and consume no inbox promotion.

Period start precedes root events. Normal root terminals and observer completion precede period settlement. Settlement commits before joined resume replies. Successor events may precede the previous joiner's reply.

## 5. Bounded drain observers — M3C05

`session.drain` retains immediate admission acknowledgment, existing `maxItems` validation/default and correlated `drain.started`/`drain.stopped` shapes.

The first observer may attach to a running or queued Session. Another overlapping observer returns CONFLICT without changes.

Count eligible inbox-root starts selected after acceptance. Exclude already running roots, mid-root steer promotions and forced history-only roots. An initial steer batch forming one root counts once. Recovery of an already-counted root does not count again.

Observer intent permits up to its remaining bounded starts. Independent input/steer intent retains its eligibility after observer completion. Joining resume creates no such intent and never replenishes observer budget.

Complete the observer after its last counted root terminates. Failure/interruption of the watched period stops it even at delivered zero. On success, limit takes precedence over simultaneous empty. At an eligibility boundary without an eligible future inbox root, stop empty. An initially empty observer does not arm future work or wait for unrelated forced spans.

Preserve existing stop reasons/codes. Original drainID, maximum, cumulative delivered and already-counted root status survive recovery of a selected claim. Observer completion does not end independently required ownership.

## 6. Capacity, queued ownership and transport — M3C04/06

`--max-active-sessions` limits **selected periods**, including cleanup/settlement. Same-Session joining/wakes consume no additional slot.

Record distinct-Session run/wake intents at capacity. Schedule reservations in acceptance order after recovery reservations, coalescing same-Session requests. Arbitrary inbox rows create no reservations.

Native active/isActive include selected periods and queued start/recovery reservations. Queued reservations use no execution slot. AwaitIdle follows both. Resume joins an existing queued reservation without upgrading force/scope.

Unselected new reservations have no period lifecycle event or durable execution claim. They can disappear on process death while admitted inbox facts remain. Waiting recovery retains its prior durable claim.

Interrupting a queued reservation returns true, removes its old intent, resolves resume waiters as INTERRUPTED and preserves pending items. With no pre-existing running root, history is unchanged; no root/period lifecycle is manufactured. Attached observers stop interrupted.

Queued recovery cancellation preserves M3A behavior: terminalize an existing running root as interrupted/user with unchanged counters, stop its observer with original correlation/progress, and release the claim. Its root interruption event has `periodID:null`, because no current period was selected. Between-root cancellation preserves the last completed root. Never manufacture a period start.

At most eight outstanding wait-class commands are accepted process-wide: resume, awaitIdle and interrupt with awaitSettlement true. A ninth valid wait-class command returns BUSY before intent registration. Controls/admission remain serviceable with all eight occupied. Deferred responses and repeated public IDs must remain correctly correlated.

An **observed HTTP disconnect** detaches that request's waiter and relinquishes its wait-command slot. It does not cancel registered intent, execution or durable admission. Merely submitting an unobserved request still does not prove admission.

**JSONL stdin EOF and inherited termination signals retain bounded shutdown behavior.** They stop admission/scheduling, interrupt selected work and cancel queued reservations. Dropping a library waiter or disconnecting one HTTP client does not trigger process shutdown. Inherited cleanup bounds and best-effort shutdown delivery remain.

## 7. Claims and old profiles — M3C06

Preserve existing isolated database compatibility and M3A/B physical/logical claims. Missing historical accounting policy means physical. Version evolution alone is not a recovery mismatch. Preserve managed mismatch rejection and explicit off-abandonment.

Recover old active roots with original counters, allowance, promotion/output limits, recovery attempts and retry deadlines. Preserve committed spans; discard uncommitted partial output as previously specified.

An old between-root drain frontier means bounded continuation—not a forced nullable root or unbounded run. Completing an old single-root claim creates no independent input intent.

Selected periods retain one claim through coalesced drains and observer transitions. Release on success/failure/user or inactivity interruption; retain on shutdown/death. Preserve selected execution eligibility and observer policy sufficiently to recover without broadening bounded or steer-only intent. Recovery does not reconstruct RPC waiters or replay doorbell notifications.

Preserve M3A recovery priority, attempt charging, notices, exhaustion and at-least-once guarantees. Restarted periods receive fresh periodIDs; historical records need no invented IDs.

## 8. Qualification and compatibility — M3C07

Intentionally supersede:

- Earlier readiness/SSE versions.
- Admission-only, one-item resume and same-Session resume BUSY.
- Capacity rejection of recorded starts instead of queued scheduling.
- Prompt's former BUSY/default-queue behavior.
- Interrupt's null result.
- Root-only lifecycle/status expectations.
- Bounded-drain expectations that discard independent intent.

Preserve unrelated qualified bounds, idempotency, tool behavior/linkage, provider classifications, retry schedules/deadlines, physical/logical accounting, final-allowance constraints, recovery policy/counters, committed history, authentication, body/frame limits and correctly correlated transport behavior.

Tester owns the new public integration/e2e tests, the specifically listed retained test modules for intentional assertion/helper updates, and necessary opaque `rust/e2e/fixtures/m3c-*` artifacts. Tester may read its owned harness, never production implementation.

Before fixture writes, coordinator must approve the exact producer plan: preserved qualified M3B executable/hash, public configuration/commands, fixed provider endpoint/project settings, public crash/capture point, opaque copy/hash procedure and expected recovery outcomes. Generate fixtures through that binary's public interface only. No SQL inspection/editing. Routine CI consumes committed bytes without the old executable, regeneration requirement or coverage skips.
