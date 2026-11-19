# M0.44.r04 first admission wins v1.1

Story 1-133. M0.44.r01 accepted. Baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Existing scoped test supports the contract. New Original evidence is needed for the explicit four outcomes, persisted snapshots and passive scheduler calls.

Implementer owns only `specs/evidence/rust-m0r4-first-admission/run-probe.ts`. Use the exact inputs and receipt shape from the public contract as included in your implementation brief. No production changes.

- **FI01** Two separate fresh sessions and user/synthetic items. First admission on one scoped handle, both retries through a second. Use actual namespace Session.make from @opencode/core/session/session and its forSession factory in the real host layer. Use public root Session.Service for session creation.
- **FI02** First pending item and pending return strictly identical including original mode/payload and timestamp. Take external read-only snapshots before/after with complete inbox/message/event/watermark rows.
- **FI03** Promote via real SessionInbox.promote with "input"; exact count one each. Delete exactly the selected item's enqueue event in this owned database. Verify captured snapshots before/after deletion; no other mutations. Delivered retry exact first identity/payload, returned retry mode, time equal to projected message and delivered event time. Compare durable snapshots after retry and final message list. Initial and delivered timestamps represent different boundaries.
- **FI04** Passive scheduler, no models. Initial admissions admit-only, pending retries resume true, delivered retries omit resume. Order of advisory wakes user twice then synthetic twice. Record no resumes.
- **FI05** Exact four subcase IDs across two outcome records. No conflict/restart/concurrency claim.
- **FI06** Borrow wired Core layer/projection/scope shape from durable-delivery; no HTTP listener. Process cwd owned workspace. Independent read-only snapshots, one synthetic owned DB, two real host-scope markers and natural exit. Operation40/disposal10/outer65 seconds. Coordinator binds all modules, runtime profile, sources, tool and verifier then runs once. Canonical and independent review required.
