# SSE cursor and order

The pinned protocol exposes two SSE routes. `GET /api/experimental/session/:sessionID/log` reads durable events in ascending aggregate sequence. Its optional `after` cursor is exclusive, and the endpoint returns a snapshot unless `follow=true`. `GET /api/event` provides volatile events with no declared replay cursor.

A snapshot ends with `log.synced` at the captured aggregate watermark. A cursor at or above the watermark returns only that marker. Empty history has no sequence value in the marker. Skipped event types can leave gaps in the visible sequence. The source-defined data codec emits the event name `message` without an SSE `id`. Durable JSON IDs and sequence numbers carry application-level identity.

The accepted native run on OpenCode 2.0.16 read sequence 3 at timestamp 130, sequence 4 at timestamp 120, and then the marker at watermark 4. A second read using `after=3&follow=false` returned sequence 4 and the same marker. This observation is for session `ses_sf_v2` and case `current:20260923013825_project_time_active`. The source contract and decoded observations are enumerated in the [evidence map](evidence/rust-m0r1-sse-cursor/candidate.json), with qualification scope defined by the two exact queries.

The observation reuses the accepted fixture-order result. Replay-to-live timing, raw frame bytes, Unicode, cancellation, disconnect, backpressure and hidden retry have separate qualification tasks.
