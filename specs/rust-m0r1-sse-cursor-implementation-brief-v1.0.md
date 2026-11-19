# SSE cursor and order implementation brief v1.0

M0.39.r01, story 1-048. M0.38.r01–r04 are accepted. Reuse the exact existing native same-baseline session.log runtime from 1-035.

- SC01. Exactly two pinned protocol SSE routes. GET /api/experimental/session/:sessionID/log has optional nonnegative integer after and optional boolean follow. GET /api/event is volatile and has no declared replay cursor.
- SC02. Exclusive cursor, ascending aggregate sequence, omitted cursor includes sequence zero, default follow=false, timestamps do not determine ordering.
- SC03. Replay emits one synced marker carrying the captured aggregate watermark. Empty history omits marker seq. At or beyond watermark has no replay rows and preserves the marker. Unrecognized durable types may leave sequence gaps.
- SC04. Data SSE codec emits the event name message and does not supply SSE id. Application JSON event ID and durable seq carry separate data-level identities. This item is source-derived; retained output has decoded payloads only.
- SC05. Bind accepted qualification, verification, runtime binding/result, namespace, launch and parent cleanup. Observed seq3 then 4 at timestamps130 then120, followed by synced4. after=3&follow=false yields seq4 then synced4. Both processes exited0, were reaped and each listener closed. Owned root removed.
- SC06. Produce source anchors, finite contract map, frozen public expectations, independent verification and qualification. Replay/live, Unicode, reconnect, cancel/backpressure and retry belong to later stories.

Private pinned anchors include packages/{protocol,server,core,schema}/src group, handlers, bus and event definitions, plus installed Effect HttpApiBuilder/HttpApiSchema at lock pin. Existing materials are immutable. New artifacts live only under specs/evidence/rust-m0r1-sse-cursor/ and companion documents.
