# Public acceptance brief v1.0 — 1-167 / M0.48.r03

- **OC01**. Approved ordering receipts show steered compaction before pending steers up to an earlier move, queue/steer and active-tool boundaries. Empty-history unavailable remains distinct.
- **OC02**. Two unchanged cases: lists an unhandled compaction until it is cancelled, preserves both earlier steers when prioritized compaction is cancelled. Cancelling clears pending control and readiness. Exactly two observed requests, STEER_A then STEER_B, durable IDs preserve order and there is no projected cancelled message in the active case.
- **OC03**. Fresh healthy source and destination. Real Session synthetic queue KEEP_PENDING then queued move. Before cancel, inbox contains those two items and placement is source. Cancel exact generated move ID. After cancel same synthetic only, no location change, no moved outcome or projected move. Repeat returns Session.InboxConflictError with same IDs. Direct passive execution, observe directory and scope cleanup.
- **OC04**. Scope pending cancellations and ordering. In-flight interruption, destination rejection and Jobs separate.
- **OC05**. Retain exact public inputs/outputs, digests and cleanup where applicable. Two selected original tests and one owned derived test. Canonical and independent review.
- **OC06**. Owned directories, private loopback, no external model/network, 180s outer and complete natural exit/reap and root removal.
