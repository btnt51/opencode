# M3D public interface schedule v1.3

Planning contract for M3D01–08, accompanying paired v1.5 briefs. Their
execution-only amendment permits isolated source/test writing after contract and
plan acceptance; runtime execution, integration and acceptance remain gated on
frozen M3C qualification.
No implementation or acceptance is claimed by this document.

2026-11-08: coordinator accepted this interface and both v1.2 briefs after
independent planning review resolved cancellation/error precedence. No remaining
planning findings were reported. Implementation remains gated on full M3C
qualification; this is contract approval, not implementation acceptance.

## Rust interface

Public module `opencode_rust::session_step`. All fields below are public.
Enums/structs derive Clone, Debug, PartialEq; integer-only identity/state types
also derive Eq. Outcome has conditional Clone/Debug/PartialEq when E supports
those traits; E need not be Clone. Driver need not be cloneable.

```rust
use std::future::Future;
use std::pin::Pin;
use opencode_rust::session_execution::CancelSignal;

pub type CallbackFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;
pub struct ModelRef {
    pub id: String,
    pub provider_id: String,
    pub variant: Option<String>,
}
pub struct Scope {
    pub session_id: String,
    pub agent: String,
    pub model: ModelRef,
}
pub struct SessionError {
    pub r#type: String,
    pub message: String,
    pub status: Option<u16>,
}
pub enum Rebuild { Full, RotateAndFull }
pub enum PrepareMode { Normal, Full, RotateAndFull }
pub enum FailureKind {
    Provider {
        retryable: bool,
        interrupted_stream: bool,
        rejection: Option<Rebuild>,
    },
    ContextOverflow,
    Terminal,
}
pub struct Failure {
    pub code: String,
    pub error: SessionError,
    pub kind: FailureKind,
    pub retry_after_ms: Option<u64>,
}
pub enum AttemptResult {
    Completed { needs_continuation: bool },
    Failed {
        failure: Failure,
        output_started: bool,
        tools_interrupted: bool,
    },
}
pub enum Decision { Stop, Retry { delay_ms: f64 } }
pub struct RetryInput {
    pub scope: Scope,
    pub error: SessionError,
    pub attempt: u32,
    pub proposed: Decision,
    pub fallback_delay_ms: u64,
}
pub struct AttemptInput {
    pub scope: Scope,
    pub step: u64,
    pub attempt: u32,
    pub physical_attempt: u64,
    pub assistant_id: String,
}
pub enum Next { Retry, Continue }
pub enum Stage {
    Ready { mode: PrepareMode },
    InFlight,
    Deciding {
        failure: Failure,
        output_started: bool,
        retry_attempt: u32,
        proposed: Decision,
        fallback_delay_ms: u64,
    },
    Waiting { at_ms: u64, delay_ms: u64, next: Next },
    Finished { needs_continuation: bool },
    Failed { failure: Failure },
}
pub struct State {
    pub scope: Scope,
    pub step: u64,
    pub assistant_id: String,
    pub attempts: u32,
    pub physical_attempts: u64,
    pub physical_limit: u64,
    pub scheduled_retries: u32,
    pub full_rebuild_used: bool,
    pub overflow_rebuild_used: bool,
    pub stage: Stage,
}
pub enum Action {
    AttemptStarted { input: AttemptInput },
    Rebuild { mode: PrepareMode },
    RecoveredOverflow,
    RetryOffered {
        failure: Failure,
        output_started: bool,
        retry_attempt: u32,
        proposed: Decision,
        fallback_delay_ms: u64,
    },
    RecoveryScheduled {
        failure: Failure,
        output_started: bool,
        attempt: u32,
        retry_attempt: u32,
        delay_ms: u64,
        at_ms: u64,
        next: Next,
    },
    AppendContinuation { text: String, assistant_id: String },
    Completed { needs_continuation: bool },
    Failed { failure: Failure, output_started: bool },
}
pub enum Outcome<E> {
    Completed { needs_continuation: bool },
    Failed(Failure),
    DriverFailed(E),
    Interrupted,
    LimitExceeded,
}
pub trait Driver: Send {
    type Error: Send + 'static;
    fn now_ms(&self) -> u64;
    fn new_assistant_id(&mut self) -> String;
    fn prepare<'a>(&'a mut self, scope: Scope, mode: PrepareMode,
        cancel: CancelSignal) -> CallbackFuture<'a, Result<(), Self::Error>>;
    fn attempt<'a>(&'a mut self, input: AttemptInput,
        cancel: CancelSignal) -> CallbackFuture<'a, Result<AttemptResult, Self::Error>>;
    fn retry<'a>(&'a mut self, input: RetryInput,
        cancel: CancelSignal) -> CallbackFuture<'a, Result<Decision, Self::Error>>;
    fn compact<'a>(&'a mut self, scope: Scope,
        cancel: CancelSignal) -> CallbackFuture<'a, Result<bool, Self::Error>>;
    fn commit<'a>(&'a mut self, state: State,
        action: Action) -> CallbackFuture<'a, Result<(), Self::Error>>;
    fn wait_until<'a>(&'a mut self, at_ms: u64,
        cancel: CancelSignal) -> CallbackFuture<'a, Result<(), Self::Error>>;
}
pub async fn run_step<D: Driver>(state: State, driver: &mut D,
    cancel: CancelSignal) -> Outcome<D::Error>;
```

The run_step future must be Send. Borrowed boxed futures require no async-trait,
GAT or new dependency on Rust1.85.1. This schedule has not yet been compiled.

## Callback semantics

Fresh State: positive step, unique nonempty assistant_id, zero attempts and
scheduled_retries, unused rebuild flags, Ready(Normal). physical_attempts carries
root cumulative count; native physical_limit is128.

Every attempt reloads/prepares context. Atomic commit(AttemptStarted) admits
incremented counters before attempt. Crash between admission and invocation
consumes the admitted attempt without implying a request reached the provider.
commit atomically records supplied State/Action and settles buffered span/tools
when required. Never race cancellation against or drop commit. Failed commit
returns DriverFailed with no later attempt. Recovery actions must be idempotent
using supplied state/identities. AppendContinuation atomically creates the
synthetic message and records its distinct nonempty new assistant ID.

Noncommit callbacks are prepare, attempt, retry, compact and wait_until. Await
cooperative cleanup without dropping their futures. Immediately after completion,
inspect the period CancelSignal: observed cancellation returns Interrupted
regardless of Ok/Err. Otherwise propagate callback errors as DriverFailed
unchanged and process successful results. Provider failure uses
AttemptResult::Failed, not driver error.

Always await commit without racing cancellation or dropping its future. Err
returns DriverFailed unchanged even with concurrent cancellation. After successful
commit inspect cancellation before any subsequent action; observed cancellation
returns Interrupted. These are run_step outcomes. The enclosing Coordinator
retains its independent period-outcome precedence: accepted interruption may
select an interrupted period despite a drain error, without erasing the error
returned by run_step.

wait_until uses absolute UTC, tolerates elapsed deadlines, never succeeds early.
Tests may supply controlled clocks; production uses UTC/cancellable waiting.
Recovering InFlight discards uncommitted fragments and freshly prepares Normal
without invented backoff. Waiting retains deadline/next action. Terminal saved
stages return saved outcome without callbacks. Caller begins the next logical
Step. Exhausted physical limit prevents preparation and provider attempts.

## Recovery decisions

Ordinary provider proposal: retry when retryable, or when output_started and
interrupted_stream. Offer even false proposals to retry. tools_interrupted,
Terminal and ContextOverflow bypass the hook.

Ten durably admitted decision opportunities per Step, including veto;
admission precedes dispatch. Replay of the SAME opportunity does not consume
another one. Hook attempt values2–11. Exhaustion returns underlying failure with no
eleventh hook call. Proposed delay follows retained M3B jitter/hint rules.
retry_after_ms is an already classification-eligible hint subject to retained
cap. Finite nonnegative plugin delays round upward; invalid values fall back to
proposed delay. Valid plugin delay is not capped by the provider-hint cap.
Unrepresentable integer/deadline arithmetic returns LimitExceeded.

Pre-output retry keeps assistant ID. Accepted post-output recovery settles
failed span/tools, checkpoints Waiting(Continue), waits, appends synthetic/new
assistant ID atomically, then prepares. Denial/exhaustion settles failed output
without synthetic continuation.

First pre-output rejection checkpoints consumed full_rebuild_used and
Ready(Full|RotateAndFull), immediately prepares, and emits no hook/retry event.
Repeated rejection uses ordinary provider policy with default false proposal,
regardless of its retryable/interrupted_stream fields. Hook may explicitly
permit scheduled retry; no second immediate rebuild.

Pre-output overflow calls compact only while allowance unused. true checkpoints
consumed allowance, new assistant ID and fresh Normal preparation. false returns
original overflow; callback error returns DriverFailed. Post-output overflow or
overflow after successful recovery returns original failure.

## Native wire and history

Keep JSONL m2a/2 and HTTP m2b/2. Changes are additive except explicitly superseded
logical incomplete-output expectations. Existing attempt.started.attempt remains
within-Step Physical Attempt. Existing retry.scheduled fields remain; add
retryAttempt (hook ordinal) and mode (retry|continue). For example:

```json
{"event":"retry.scheduled","sessionID":"S","itemID":"I","step":1,"attempt":3,"delay":2000,"at":1700000002000,"code":"PROVIDER_PROTOCOL","retryAttempt":2,"mode":"continue"}
```

attempt is the next within-Step Physical Attempt. Immediate rebuilds emit no
retry.scheduled. No new provider error codes.

Logical assistant messages add id; failed messages also add finish:"error" and
error:{code}. Continued output uses a distinct assistant id. Historical completed
messages need no retrofit. Provider lowering removes annotation/storage fields.
Synthetic continuation shape is exactly:

```json
{"seq":3,"role":"user","content":"The previous response was interrupted. Continue from where you left off without repeating completed content.","type":"synthetic"}
```

seq is assigned durable sequence, not fixed3. No itemID. Provider lowering removes
seq/type, producing ordinary user content. For partial "Partial" then success
" remainder", history is root user, failed assistant "Partial", synthetic user,
successful assistant " remainder". Continuation request includes settled partial
assistant and linked tool results before synthetic user.

Recognized incomplete tool arguments receive linked string result "TOOL_FAILED"
without execution. Complete valid calls settle first. Tool denial/interruption
suppresses recovery. Final-allowance prohibition precedes tool execution.

Native errors retain sanitized codes: persistence STORAGE_FAILED; host
retry/lifecycle BRIDGE_FAILED; cancellation INTERRUPTED; independent limits
LIMIT_EXCEEDED. Provider codes remain. Hook failure never silently vetoes/bypasses.

## Plugin selection and retry dispatch

CLI --plugin ABS_PATH repeats in order; --plugin-mode promise|effect must appear
with at least one plugin, and plugins require a mode. Paths must be existing
absolute files. Invalid/missing/duplicate mode or invalid combination exits2
before readiness/provider access. No flags preserve legacy selection.

session.create accepts optional plugins:{mode:"promise"|"effect",paths:string[]}.
It overrides CLI defaults; same validation returns INVALID_REQUEST. First
creation persists selection; repeat preserves it. History adds
pluginSelection:null|{mode,paths}; null means legacy. Expose no host handles.

Instance identity includes Location and ordered selection. Equal selections may
share; different selections cannot share registrations/state. Reopen restores
selection. Preserve active-claim configuration protections. Instance-capacity
exhaustion returns LIMIT_EXCEEDED before Session creation. Handles are
generation-bound and never persisted.

Host JSONL addition:

```json
{"id":1,"op":"session.retry","instance":"HANDLE","event":{"sessionID":"S","agent":"m2a","model":{"id":"MODEL","providerID":"native"},"error":{"type":"provider.invalid-output","message":"PROVIDER_PROTOCOL"},"attempt":2,"decision":{"retry":true,"delay":2000}}}
```

Result {decision:{retry:false}} or {decision:{retry:true,delay:NUMBER|null}}. Dispatch
actual ordered/filterable V2 registrations of selected instance. Preserve normal
host envelope/handle/contention/timeout/cancellation rules. Invalid input:
INVALID_REQUEST; handle: INVALID_HANDLE; execution: CALL_FAILED.

Native scope uses configured model ID, providerID native, agent m2a, not a richer
catalog. Native errors use baseline structured types, sanitized code messages,
optional available status. Callback drivers may supply richer errors.

Promise/Effect registrations execute unchanged; no registrations pass proposal
through. Dispose/reload removes registrations and stale handles remain invalid.
Only retry compatibility is added; other unsupported domains remain obligations.

## Acceptance matrix

| Behavior | Public callbacks | Native JSONL and HTTP |
| --- | --- | --- |
| Pre-output/mixed shared retry allowance | Required | Required |
| Text/read/EOF continuation and durable history | Required | Required |
| Tool settlement/final allowance | Required | Required |
| Veto/enable/delay/scoped V2 plugins | Required | Required |
| Immediate rejection/full-context rotation | Required | No transport claim |
| Overflow success/failure/bound | Required | No compaction claim |
| Cancellation/cleanup/callback errors | Required | Required |
| Durable restart/old profiles/counters | State resumption | Required |
| Actual native use of shared orchestration | — | Independent source review |

## Durable decision and invalid-delay amendment — v1.2

Types containing Decision support PartialEq, not Eq, including Stage and State.

For an eligible provider failure with allowance remaining, select fallback delay
using retained scheduling/hint rules EVEN for false proposal. retry_attempt is
previous scheduled_retries +2. Increment scheduled_retries once and atomically
commit Deciding through matching RetryOffered before hook dispatch. Observe
cancellation after commit, then invoke retry with saved inputs. Saved proposal
is Stop or Retry with finite integer fallback; separately stored fallback is
authoritative for invalid hook delays.

For output_started:true this commit persists failed assistant and settled tool
results. Tool work/cleanup finish BEFORE commit; commit does not execute tools.
Pre-output admission creates no otherwise empty failed assistant. Subsequent
RecoveryScheduled/Failed reference the same attempt/assistant without repeated
settlement. Veto returns original failure after terminal settlement; acceptance
persists normalized delay/deadline/next stage before another attempt.

Durable decision identity: (scope.session_id, assistant_id, retry_attempt). No
new hook-event identity field. Recovery from Deciding calls no prepare, attempt,
compact or new_assistant_id; increments no attempt/physical/scheduled counters;
regenerates no proposal/fallback; repeats no committed tools. Invoke retry with
saved scope/error/ordinal/proposal/fallback and apply normal cancellation/commit
rules. Hook replay is at-least-once; an uncommitted result may differ on replay.
After RecoveryScheduled commits, resume deadline without hook replay. Assistant
identity stays unchanged until existing continuation-admission boundary.

Host returns original enabled delay only if finite, nonnegative JS number; else
null (NaN, infinities, negative, missing/undefined and nonnumeric values). Rust
uses admitted fallback for null, not zero/veto/error. Direct Rust invalid
Decision::Retry delays use the same saved fallback. Host preserves valid values;
Rust rounds upward and enforces representability. Malformed decision
discriminants remain execution failures. Host INPUT is unchanged: false proposal
is {retry:false} without delay. Rust sends no extra fallback V2 event field; host
does not calculate timing.

Example: previous scheduled_retries0, fallback2100ms, Stop proposal. Admission
records scheduled_retries1, retry_attempt2, fallback2100. Plugin enables with
NaN; host returns {decision:{retry:true,delay:null}}; Rust schedules2100ms from
decision completion and saves absolute deadline. Crash during hook resumes the
same attempt2 with fallback2100, not attempt3/new provider request. Post-output
RetryOffered commits failed partial once; only accepted decision plus completed
waiting admits synthetic user/new assistant. Independent restart limits remain.

## Nondestructive retry cancellation — v1.3

Host operation:

```json
{"id":"cancel-18","op":"session.retry.cancel","requestID":17}
```

Both IDs are strings (including empty) or JSON safe integers. requestID is
required and identifies original HOST request, not Session/hook/durable decision.
Control id must differ by JSON type/value; numeric17 differs from string"17".
Equal IDs: INVALID_REQUEST. No instance selector required; extra fields ignored.
Invalid envelope: retained null-ID INVALID_REQUEST. Valid envelope/invalid fields:
INVALID_REQUEST correlated to control ID.

Controls bypass ordinary queue/RESOURCE_BUSY, require no open default SDK/handle.
New cancellation of active session.retry aborts its signal, waits hook cleanup,
prevents successful decision reply, and emits exactly one sanitized original:

```json
{"id":17,"ok":false,"error":{"code":"CALL_FAILED","message":"RPC call failed"}}
{"id":"cancel-18","ok":true,"result":{"cancelled":true}}
```

Original reply MUST be written before accepting acknowledgement. No plugin text,
stack or hook error enters failure. Valid unknown/completed/nonretry/already
cancelled target returns success {cancelled:false}. Repeated cancellation during
cleanup also waits cleanup/original reply. Same-target acknowledgements retain
control arrival order; never duplicate original reply. Terminal reply already
queued for writing counts completed and cannot be replaced.

Preserve instance identity/registrations/other invocations. Target retains busy
reservation through cleanup, original reply and accepting acknowledgement. Other
ordinary operations retain queue/busy rules; unmatched controls neither cancel
nor unblock them. Other ordinary reply-ordering rules remain unchanged.

Effect cancellation interrupts hook and awaits finalizers. Promise work remains
cooperative without new signal parameter. No successful acknowledgement before
cleanup. Existing deadlines/bounded cleanup supervision apply; if cleanup cannot
finish, existing nonzero termination may omit pending reply/ack.

Native bridge consumes both correlated replies before reuse. NativeSession.interrupt
and session.interrupt signatures/results/settlement unchanged. Both companion
briefs v1.5; coordinator accepted this exact amendment. M3C execution freeze is
lifted; M3D acceptance remains pending checks and independent review.
