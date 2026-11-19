# Durable SSE replay to live implementation brief v1.0

LV01–LV06, M0.39.r02, 1-067. M0.39.r01 is accepted. The prior exact observed snapshot scope does not establish the next live update.

Use pinned OpenCode 2.0.16 in an owned private loopback namespace. POST /api/session with title SSE initial and owned location.directory returns HTTP200 and data.id. PATCH /api/session/{id} with SSE replay returns HTTP204. Durable follow=true replay starts at sequence 0.

After reading replay sequence 0, PATCH SSE boundary. Require replay sequence 1, one log.synced with watermark 1, then live sequence 2. After consuming marker and live sequence 2, PATCH the exact UTF-8 synthetic title from the shared binding. Require sequence 3, unique event IDs and the same session aggregate. These are externally observable barriers.

Retain request statuses/timing, ordered frames, frame bytes and app exit0/reap/listener-refusal/root cleanup. Share only the same bounded native launch with M0.39.r03 under its separate reservation. Do not widen to disconnect/reconnect, cancellation/backpressure or retry. Pinned source anchors are protocol groups/session, server handlers/session, core bus and session aggregate, schema session-event. Existing snapshot K/N artifacts remain immutable.
