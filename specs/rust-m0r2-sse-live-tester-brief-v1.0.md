# Public SSE replay to live test v1.0

LV01–LV06. Return a plan before authoring. Owned path rust/e2e/tests/sse-live/. Use only supplied approved binding, synthetic auth and public HTTP. Coordinator owns outer namespace and cleanup.

Create owned session with POST /api/session including location.directory and title SSE initial. Require HTTP200 and data.id. PATCH /api/session/{id} with title SSE replay, require204. Read GET /api/experimental/session/{id}/log?follow=true. After receiving sequence 0, PATCH SSE boundary. Require sequence 1, marker log.synced at 1, and live sequence 2. Then PATCH exact supplied Unicode title, require live sequence3. All selected event IDs unique with matching session identity. Ordered selection exactly [0,1,marker1,2,3].

For the shared capture, also open volatile GET /api/event before the durable subscription, expect server.connected, and record the matching selected Unicode rename plus raw frames. Keep bounded reads and stop after assertions. Close both connections; after server stdin EOF verify exit0, reap and loopback listener refusal. Emit actual statuses, selected timestamps, ordered payloads, raw entity-body capture and sanitized LV ID failures. Root removal is separately verified by coordinator. No production inspection.
