# Public SSE replay to live test v1.0

LV01–LV06. Return a plan before authoring. Owned path rust/e2e/tests/sse-live/. Use only supplied approved binding, synthetic auth and public HTTP. Coordinator owns outer namespace and cleanup.

Create owned session with POST /api/session including location.directory and title SSE initial. Require HTTP200 and data.id. PATCH /api/session/{id} with title SSE replay, require204. Read GET /api/experimental/session/{id}/log?follow=true. After receiving sequence 0, PATCH SSE boundary. Require sequence 1, marker log.synced at 1, and live sequence 2. Then PATCH exact supplied Unicode title, require live sequence3. All selected event IDs unique with matching session identity. Ordered selection exactly [0,1,marker1,2,3].

For the shared capture, also open volatile GET /api/event before the durable subscription, expect server.connected, and record the matching selected Unicode rename plus raw frames. Keep bounded reads and stop after assertions. Close both connections; after server stdin EOF verify exit0, reap and loopback listener refusal. Emit actual statuses, selected timestamps, ordered payloads, raw entity-body capture and sanitized LV ID failures. Root removal is separately verified by coordinator. No production inspection.

## Persistent public server profile v1.1

Same LV01–LV06 HTTP case. Use the supplied persistent-profile runtime binding and authorized host script. Require Bun version 1.4.2 from the pinned binary, readiness version/profile/PID and HTTP application version 2.0.16. The public HTTP path, synthetic input and order are identical to v1.0. After stdin EOF require exit0/reap/listener refusal. Observe the explicit persistence scope, whose ordering does not project to the separate compiled CLI marker-only observation.

## Readiness operation v1.2

The persistent profile may produce incidental stdout lines before readiness. Read bounded complete lines until the approved exact JSON record with url, profile, pid and version. Use the expected child PID, app version 2.0.16, exact persistent profile and loopback nonzero port. Ignore unrelated diagnostics. Reject an invalid matching record, EOF or deadline before readiness. Continue draining both pipes and retain only counts, hashes and sanitized categories. The HTTP and Unicode acceptance criteria are unchanged.
