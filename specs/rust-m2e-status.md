# M2E durable FIFO inbox

2026-11-08. Contracts: [implementation](rust-m2e-implementation-brief.md), [public tests](rust-m2e-tester-brief.md).

Rust now supports admit-only `session.enqueue` during active execution, pending cancellation via `session.inbox.cancel`, durable FIFO ordering, retained cancelled item identities, and pending count/UTF-8 byte bounds. Explicit resume preflights the existing history cap before delivery and executes exactly one item. The experimental HTTP adapter forwards both new operations. No schema/version change or TypeScript runtime changes.

Final-source Rust fmt, locked/offline check, all-target Clippy with warnings denied, cargo test and release build passed. Cargo has zero unit tests; behavior is tested through public e2e. Root Bun check passed 35/35 cached tasks. The affected M2A/M2B regression suite passed 56 tests in 603.140s. Its existing nonfatal ResourceWarning remains. Deterministic loopback test socket creation required sandbox escalation; no external/provider/paid calls.

Native release SHA256 `114e29dc7c34f899d5138ff81141293dab52db9c4419a2fb9f28be81989f7bb2`; agent source SHA256 `3ad291b31a92d0aaa2a0513af9970efa47de0fd0f662020857f5eafe5469625e`. Independent final full inbox suite passed 13 tests in 123.001s, including HTTP forwarding, cancelled-ID retry after restart and interruption retaining later pending items. Public validation includes exact pending count/UTF-8 byte limits, unchanged rejection, capacity release, and history preflight. Delivered-ID retries remain inert and delivery frees exact-limit pending capacity, verified through added public scenarios. Coordinator repeated fmt/check/Clippy/test successfully after freeze. Final affected review passed with no remaining findings. CI YAML parsing passed; log evidence: logs/m2e-retained.log and logs/m2e-bun-check.log.

Full M0/M2 and V2 API parity remain open. Automatic draining, steering and parallel sessions are not implemented by this packet. Pending capacity is 32 items/262144 UTF-8 bytes per session; retained IDs are durable. Existing v1 isolated schema is reused. No bridge paths changed; previous bridge qualification retained. Remote CI not run.
