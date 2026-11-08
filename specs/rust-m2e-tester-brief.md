# M2E durable FIFO inbox v1.1

Target revision 2026-11-09: v1.1 deliberately aligns missing cancellation
with pinned V2. Apply in rust-continuation; the earlier v1.0 qualification remains
historical until the revised implementation passes its checks. Other requirements
are unchanged. See rust-missing-cancel-tester-brief.md for public CANCEL01–03.

M2E01: Existing agent JSONL and M2B authenticated command transport add session.enqueue {id,sessionID,itemID,text} => {sessionID,itemID} and session.inbox.cancel {id,sessionID,itemID} => null. Existing envelopes/ID/frame limits apply. Enqueue always admit-only, never wakes. New enqueue with resume present INVALID_REQUEST. Text nonempty string <=65536 UTF8 bytes, invalid INVALID_REQUEST, overflow LIMIT_EXCEEDED.

M2E02: Commit admission before reply even during active execution. History inbox lists pending items in durable admission order across restart. Global item IDs shared prompt/enqueue. After identity validation, any known same-session ID succeeds ignoring replacement text/resume, including delivered/cancelled; never reactivates. Cross-session reuse CONFLICT. Unknown session NOT_FOUND.

M2E03: Maximum32 pending/session and262144 aggregate pending text UTF8bytes including prompt-admitted entries; overflow LIMIT_EXCEEDED no writes. Cancel/delivery frees capacity, tombstones do not consume pending capacity. Existing512KiB serialized visible-history cap delivery-owned: idle resume preflights oldest user append before success reply; if nonfitting LIMIT_EXCEEDED with no inbox/history/lastExecution/provider changes, remain responsive. Admission does not promise history capacity.

M2E04: Cancel validates session then global item lookup. Unknown Session NOT_FOUND; globally unknown item in a known Session succeeds unchanged without reserving its ID; cross-Session item CONFLICT. Pending cancellation durable; repeated cancellation success; delivered/active CONFLICT, no interruption. Enqueue/cancel/history responsive during active work. Cancel no execution events/provider/tools. Retain cancelled identity permanently for idempotency.

M2E05: Idle resume consumes exactly one oldest pending item atomically into visible user history, reply before execution events. Others stay pending after completion/failure/interruption; explicit resume needed. Any resume during execution BUSY. Existing new prompt BUSY behavior unchanged, duplicates still success. Existing step/tool/events/restart semantics preserved. Existing isolated v1 DBs readable with preserved history/order and no destructive migration. FullM0/M2/V2 parity, autodrain/steer/parallel/generalplugins remain open.

M2E06: Independent public tests; Rust fmt/check/Clippy-Dwarnings/test/release;33M2A+23M2B regressions; root bun check; reviewer. No provider/paid calls, deterministic loopback only. No full bridge repeat unless bridge changes.

Tester owns only rust/e2e/test_m2e_inbox.py; plan first; no production inspection/introspection. Public launch/transport details in specs/rust-m2a-public-contract.md, rust-m2a-public-addendum.md, rust-m2b-public-contract.md. Required absolute OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Temporary DB/project, no userstate/dotenv. Public commands session.create/session.prompt/session.resume/session.history/session.interrupt/close remain normative. Cover FIFO across restart, idempotency prompt/enqueue/delivered/cancelled, exact item+byte bounds/unchanged rejection, capacity release, historycap rejection, active responsiveness/cancelconflict, explicit one-at-time delivery after success/failure/interrupt and HTTP forwarding. No private DB editing required. From rust/: PYTHONPATH=e2e python3 -m unittest test_m2e_inbox. Public failures only.
