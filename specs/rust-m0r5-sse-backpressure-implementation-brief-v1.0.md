# Native public SSE cancellation and backpressure v1.0

BP01–06, 1-113 M0.39.r05. Reuse accepted M0.39.r04 for durable close and reconnect. Pinned Original EventFeed's default volatile per-subscriber capacity is 4096. Source declares isolated termination when a lagging subscriber overflows. Public wire needs a targeted real observation that a slow client's stream terminates while a fast and fresh reader continue. Do not infer a typed wire error from a close.

Coordinator pins the persistent native host, modules, sources and exported ServerProcess.updateAvailable emitter through a bounded synthetic JSONL driver. Generate exactly 6144 events in 48 batches of128, each with version prefix bp:<six-digit-sequence>: and 16384 ASCII x. Actual numbers follow binding. Each batch waits for fast-reader last frame before next emission. Separate ready/final/healthy marker commands. No application modification or network beyond owned loopback.

Tester owns only rust/e2e/tests/sse-backpressure/. Connect fast, small-buffer slow and explicitly cancelled third reader. Send ready to three, record actual third close, pause slow, drive batches and check exact fast order/unique IDs and final marker. Drain slow under caps, validate proper prefix and same IDs as fast followed by EOF/reset without final. Fresh receives connected and healthy. Preserve IDs, streaming hashes and selected exact frame bytes. Actual separate process scope pair, exit/reap/refusal and owned root cleanup.

Limits are volatile HTTP pressure, declared tested client profiles and defaults. Durable backpressure mechanisms, hidden retries, performance thresholds and broader acceptance remain separate.
