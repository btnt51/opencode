# Public SSE cursor evidence verification v1.0

SC01–06, M0.39.r01. Send a test plan first. Use only the approved hash-bound public manifest, candidate map, expectations and chosen historic receipts. Opaque refs receive hash-only access.

Check exactly two route shapes: durable GET /api/experimental/session/:sessionID/log, optional nonnegative-integer after and optional boolean follow; volatile GET /api/event without replay cursor. Assert declared expected boundaries (omitted, exclusive, watermark at/beyond, empty, gaps, ascending seq). Their source-derived classification is distinct from observed proof.

On baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, case current:20260923013825_project_time_active and session ses_sf_v2, observed replay event IDs are evt_fixture_order_3 and evt_fixture_order_4, sequences 3 then 4 and timestamps 130 then 120. Final marker is {"type":"log.synced","aggregateID":"ses_sf_v2","seq":4}. after=3&follow=false emits only the second event then the marker. Verify native source binding, two exits 0 and reaps, listener refusal, namespace and parent cleanup. Raw SSE frame IDs and bytes remain source-only.

Reject missing claims, incorrect hashes, or promoted runtime scope. Write only a sanitized report with SC identifiers, field, per-case status and overall result. Run from rust/e2e using Python stdlib:
python3 -B tests/sse-cursor/test_evidence.py --manifest <approved> --report <owned>
Test ownership is rust/e2e/tests/sse-cursor/. No application run.
