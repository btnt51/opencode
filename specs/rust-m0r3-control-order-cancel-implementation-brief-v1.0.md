# Implementation brief v1.0 — 1-167 / M0.48.r03

- **OC01**. Exact pinned Original. Accepted r01/r02 prerequisites. Reuse SO-COMP-before/between/after, SO-TOOLS, SO-MOVE-BARRIER, SO-QUEUED-COMPACT and SO-NEXT-QUEUE for ordering. Preserve specific terminal outcomes. Source-loss move fallback cancellation is separate.
- **OC02**. Run exact unchanged “lists an unhandled compaction until it is cancelled” and “preserves both earlier steers when prioritized compaction is cancelled”. Pending item removal and empty readiness; two model requests without cancelled summary, steered user order unchanged.
- **OC03**. One owned derived case using real Session move with existing healthy paths and passive execution. Fresh source and destination, synthetic queue KEEP_PENDING then move queue. Read generated ID from inbox. Cancel exact move, assert unchanged synthetic and location, absence of projected move or terminal event and typed repeat InboxConflictError with session and inbox ID. Observe owned directories and cleanup.
- **OC04**. Pending cancellation clears the control before execution. In-flight summary interruption and destination rejection are separate.
- **OC05**. Pin exact source/manifest/fixture/tests, selected runner, Bun1.4.2, owned scope, private loopback, 180s outer cap, process reaped and root removed.
- **OC06**. Three focused cases plus accepted ordering references, canonical and independent review. Production paths none.
