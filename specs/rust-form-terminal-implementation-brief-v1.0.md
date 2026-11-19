# Form terminal behavior implementation brief v1.0

Three independently tracked tasks follow M0.41.r01. Share only approved native fixture execution and lifecycle receipts. Source contract is pinned OpenCode 2.0.16, Form schema/core, session Form handlers and public protocol errors.

- FA01–FA06, M0.41.r02 / 1-070. Submit valid HTTP reply, require204, exact answered owner detail, pending lists omit the row and exact volatile form.replied event. Native exported Form.ask consumer joins to exact answered state after valid service reply.
- FJ01–FJ06, M0.41.r03 / 1-071. Eight separately applied invalid answer variants on one pending form, each HTTP400 exact ID/message. Owner detail and pending membership remain unchanged after each. Exactly one successful form.replied in captured prefix through valid sentinel. Native exported ask remains pending after typed InvalidAnswerError, then joins after a valid answer.
- FC01–FC06, M0.41.r04 / 1-072. Explicit owner DELETE204, cancelled detail, pending list removal, form.cancelled event and repeat DELETE409. Native exported ask joins cancelled on explicit service cancel. Separately, interrupt an existing pending ask requester and observe interrupt outcome, state cancelled, absence from pending list and matching cancellation event.

The HTTP and consumer lanes have separate bodies and proof. Use pinned unchanged code, owned storage, synthetic fixtures and independent checks. Consumer disappearance means interruption of the actual waiting Form.ask caller. Scope does not extend to a remote MCP transport client. Preserve source and runtime identities, actual scope cleanup, and distinct accepted attempts and qualification links.

## Native consumer bootstrap v1.1

Use the same exported layer graph as the pinned Form tests. Project @opencode/core, @opencode/util and pinned effect into the owned runner. Run Effect.scoped with AppNodeBuilder-built Bus and Form layer backed by the existing default in-memory SQLite. No additional Location.Service layer. The rejection wire error has id and message with tag FormInvalidAnswerError, while the exported Core tag is Form.InvalidAnswerError. Await genuine Fiber interruption and observe the actual terminal result.

## Readiness and typed result operation v1.2

Launch the native CLI with serve --stdio --hostname 127.0.0.1 --port 0. Authenticate as opencode with the supplied synthetic password. Accept a bounded readiness URL, and require HTTP200 /api/info version 2.0.16 and the actual PID. Extra info fields are valid. Use nested state.status and application payload event types. After closing observers and stdin require exit0, reap and ECONNREFUSED.

Core rejection tag is Form.InvalidAnswerError with the rejected form ID. The case label remains report metadata. Fiber.interrupt returns void; await the requester with Fiber.await for its interrupted Exit. Preserve completed per-case observations and sanitize errors. Requirements and scenarios are unchanged.

## Answered requester and event barriers v1.3

Compare and persist both joined answered requester results as their complete status and exact answer. For HTTP rejection, create the bound control form after all eight rejections. Consume through that exact form.created event and require zero rejected-form reply events before this barrier. Submit the valid sentinel. Consume through the later separate cancellation event and require exactly one rejected-form reply with exact data. Retain both bounded selected prefixes and the barrier identities. Existing valid and cancellation cases retain their criteria.

## Creation-barrier identity v1.4

Select the control form.created payload through data.form.id. The replied and cancelled payload identities remain data.id. Preserve both bounded prefixes and the full answered requester results.
