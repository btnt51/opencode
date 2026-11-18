# M0.35.r02 public transport and hosting clarification v1.2

LA01–06 and the v1.1 shape remain in force. The transport values are json, sse, text-diff and websocket-upgrade. Inspect media types in successResponses under its status, then content, then the exact media type key. event.subscribe and global.event use sse with text/event-stream and their respective Event and GlobalEvent schema references. vcs.diff.raw uses text-diff with text/x-diff; charset=utf-8 and schema type string.

pty.connect uses websocket-upgrade. Its 200 successResponses content application/json schema type is boolean. Its serverOverlay.success reads WebSocket upgrade. serverOverlay.rawErrors contains numeric statuses 404, 400 and 403 with body empty and source conditions. Read the source limits as prose.

sharedConstraints is an array of id, scope, statement and authorityRefs records. Its six IDs are legacy.sdk-authorization, legacy.sdk-payload, legacy.browser, legacy.sse, legacy.raw-diff and legacy.pty-upgrade. hostingDispositions is an array of method, path, disposition and limits records. The records represent GET /doc, wildcard /* and proxy middleware with null method and null path. These are hosting notes.

Assess constraint and limitation prose manually. Preserve the same manifest allowlist and artifact hashes.
