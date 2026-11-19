# SSE disconnect and reconnect implementation brief v1.0

RC01–06, M0.39.r04, 1-098. M0.39.r02 accepted. Reuse the pinned public server-process profile with events.persist true and native Bun. Private loopback and owned storage.

Create one session, PATCH before-disconnect title, follow durable since after=0. Require rename seq1 then synced1. Open volatile stream, consume server.connected. Close both clients and record completion before mutating the session while disconnected. Reconnect durable after=1 and require rename seq2 then synced2, with seq1 absent. Open new volatile stream and observe new server.connected. PATCH again after both barriers; require seq3 on both streams with matching application ID and title. Volatile captured prefix through seq3 does not replay seq2.

Record exact HTTP statuses and timing, closed client receipts, before/after subscription identity, selected sequence and raw body prefix, scope disposal and owned root cleanup. Source-bind the session.log and volatile feed. Reuse the public helper under its hashed identity where appropriate. Preserve scope through the observed prefix; cancel/backpressure/retry are separately owned.
