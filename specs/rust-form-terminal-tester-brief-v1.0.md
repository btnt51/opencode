# Public tests for Form answer, rejection and cancellation v1.0

FA01–06 / FJ01–06 / FC01–06. Return plan before authoring. Use only approved public bindings, authenticated local HTTP or the supplied exported API operation. Test owners and commands are given per lane.

The HTTP lane creates a session and three forms with independent IDs, opens /api/event and requires initial connected before mutation. POST /api/session/<id>/form/<formID>/reply with {"answer":<binding>} returns204 for valid input. Owner detail shows exact answered state and answer; pending owner/location lists exclude the row and selected form.replied data is exactly id, sessionID, answer.

Eight rejected variants on another pending form use the exact binding messages. Each reply is400 and matching ID/message. Owner detail and list stay pending after each. End with one valid sentinel; the selected event prefix through it has exactly one form.replied for this row. DELETE another pending form returns204, owner detail cancelled, lists omit it, form.cancelled data exactly id and sessionID. Repeat cancel is409.

The consumer lane uses only approved exported Effect APIs. Start a real Form.ask scoped fiber, wait for its creation notification and then run the selected public operations. Valid reply joins answered with exact answer. Invalid reply returns typed InvalidAnswerError and leaves the requester pending; valid sentinel settles it. Explicit cancel joins cancelled. Interrupt a distinct pending requester and observe its interrupted outcome, cancelled state, list removal and matching event.

Only the coordinator runs the bounded application lanes. Synthetic IDs, expected field data, safe report operations and binding details are supplied. Preserve actuation timestamps, completion/cleanup, exclusive proof scopes, and sanitized FA/FJ/FC field errors.

## Consumer bootstrap and error shape v1.1

Use AppNodeBuilder.build(LayerNode.group([Bus.node, Form.node])) and Effect.runPromise with Effect.scoped and Effect.provide(layer). Use Form.Service, Bus.Service, Deferred, Effect and Fiber from the exported packages. The pinned graph provides native in-memory SQLite and a Form instance. No location layer is required for this direct fixture.

The HTTP rejection object has _tag FormInvalidAnswerError, id and message. The exported Core rejection tag is Form.InvalidAnswerError. For requester interruption, await Fiber.interrupt then Fiber.await and verify an interrupted Exit alongside the exact terminal Form state and event.

## Readiness and typed result operation v1.2

Launch the native CLI with serve --stdio --hostname 127.0.0.1 --port 0. Authenticate as opencode with the supplied synthetic password. Accept a bounded readiness URL, and require HTTP200 /api/info version 2.0.16 and the actual PID. Extra info fields are valid. Use nested state.status and application payload event types. After closing observers and stdin require exit0, reap and ECONNREFUSED.

Core rejection tag is Form.InvalidAnswerError with the rejected form ID. The case label remains report metadata. Fiber.interrupt returns void; await the requester with Fiber.await for its interrupted Exit. Preserve completed per-case observations and sanitize errors. Requirements and scenarios are unchanged.

## Answered requester and event barriers v1.3

Compare and persist both joined answered requester results as their complete status and exact answer. For HTTP rejection, create the bound control form after all eight rejections. Consume through that exact form.created event and require zero rejected-form reply events before this barrier. Submit the valid sentinel. Consume through the later separate cancellation event and require exactly one rejected-form reply with exact data. Retain both bounded selected prefixes and the barrier identities. Existing valid and cancellation cases retain their criteria.

## Creation-barrier identity v1.4

Select the control form.created payload through data.form.id. The replied and cancelled payload identities remain data.id. Preserve both bounded prefixes and the full answered requester results.
