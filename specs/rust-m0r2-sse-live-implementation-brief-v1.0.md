# Durable SSE replay to live implementation brief v1.0

LV01–LV06, M0.39.r02, 1-067. M0.39.r01 is accepted. The prior exact observed snapshot scope does not establish the next live update.

Use pinned OpenCode 2.0.16 in an owned private loopback namespace. POST /api/session with title SSE initial and owned location.directory returns HTTP200 and data.id. PATCH /api/session/{id} with SSE replay returns HTTP204. Durable follow=true replay starts at sequence 0.

After reading replay sequence 0, PATCH SSE boundary. Require replay sequence 1, one log.synced with watermark 1, then live sequence 2. After consuming marker and live sequence 2, PATCH the exact UTF-8 synthetic title from the shared binding. Require sequence 3, unique event IDs and the same session aggregate. These are externally observable barriers.

Retain request statuses/timing, ordered frames, frame bytes and app exit0/reap/listener-refusal/root cleanup. Share only the same bounded native launch with M0.39.r03 under its separate reservation. Do not widen to disconnect/reconnect, cancellation/backpressure or retry. Pinned source anchors are protocol groups/session, server handlers/session, core bus and session aggregate, schema session-event. Existing snapshot K/N artifacts remain immutable.

## Persistent public server profile v1.1

The compiled CLI witness from attempt 1 accepted the two mutation requests and emitted only the captured watermark. Preserve the separate default profile. For the positive case, call public @opencode/server/process ServerProcess.start with hostname 127.0.0.1, port 0, synthetic password, app version 2.0.16, owned database and configuration, events.persist true, models.fetch false and both filesystem watcher options false. Use native pinned Bun plus pinned hydrated packages. The wrapper runs in Effect.scoped, writes readiness after boot, awaits stdin EOF and records actual disposal. Bind exact options and module paths. No CLI equivalence claim.

## Readiness operation v1.2

The persistent profile may produce incidental stdout lines before readiness. Read bounded complete lines until the approved exact JSON record with url, profile, pid and version. Use the expected child PID, app version 2.0.16, exact persistent profile and loopback nonzero port. Ignore unrelated diagnostics. Reject an invalid matching record, EOF or deadline before readiness. Continue draining both pipes and retain only counts, hashes and sanitized categories. The HTTP and Unicode acceptance criteria are unchanged.
