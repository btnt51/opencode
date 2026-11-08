# M2F automatic native FIFO drain v1.0

M2F01: JSONL/M2B command session.drain {id,sessionID,maxItems?} => null. maxItems default32 integer1..32; bool/null/fraction/outofrange INVALID_REQUEST. Existing ID/session rules, unknown session NOT_FOUND; any active execution/drain BUSY. Existing prompt/enqueue/one-item resume defaults unchanged.

M2F02: Idle acceptance preflights oldest pending against512KiB history cap before reply. Initial failure LIMIT_EXCEEDED no writes/events/provider. Otherwise reply first, drain.started then oldest item delivery/execution. After success automatically run next pending FIFO without further input. Same-session newly enqueued eligible, cancelled skipped, other sessions parked. Count delivered items incl failed/interrupted. Stop at maxItems even if empty simultaneously (limit precedence). Empty initial queue started/stopped empty0, never arms future work.

M2F03: First execution failure stops without retry/replay/next delivery. Later history cap failure leaves remaining pending and last completed history/execution unchanged, stop history_limit. Interrupt draining session clears intent, interrupts active and stops interrupted; another known idle session interrupt no-op. Close/EOF/signals stop scheduling, existing cleanup. Intent process-local, restart keeps pending/restart interruption but no provider automatically.

M2F04: New events drain.started {event,sessionID,drainID:COMMAND_ID}; drain.stopped {event,sessionID,drainID:COMMAND_ID,reason:empty|limit|failed|interrupted|history_limit|shutdown,delivered:INTEGER,code:null|ERROR_CODE}. Exactly one stopped per started in normal operation, shutdown events best effort. code failure code for failed, LIMIT_EXCEEDED history_limit, null otherwise. Reply precedes started/all item events; stopped after last item terminal. State changes precede terminal event. Empty emits pair delivered0. Existing per-item events/history unchanged.

M2F05: Preserve M2E bounds/idempotency/cancel. Duplicate prompt/enqueue inert,no budget extension. Commands/history/admission responsive during held provider. Ordinary prompt/resume never auto drain. One global execution. No schema/persistent drain marker/steering/parallel/V2parity/full M0/M2 qualification.

M2F06: Rust fmt/check/Clippy-Dwarnings/test/release; independent new tests; retained33M2A+23M2B+13M2E; root Bun check; review/commit. Deterministic loopback only, no paid calls.

Implementer owns rust/cli/src/agent.rs, serve.rs only if forwarding needs. Reuse common transactional delivery/execute logic, not synthetic input commands. Await completion without blocking commands. Handle shutdown before scheduling more. Coordinator owns docs/briefs/CI; tester rust/e2e/test_m2f_drain.py.

Public operation note: process-death validation may SIGKILL only the owned temporary agent during a held deterministic request, reopen that temporary DB and observe no automatic provider request. Shutdown event delivery remains best effort. This adds no behavior requirement.

Public acceptance operations checklist (existing M2F04/05): verify original HTTP drainID with string/numeric request IDs, including intervening ordinary commands and rejected concurrent drain; explicit HTTP maxItems and invalid values follow JSONL rules. Verify ordinary resume with multiple pending items executes one only; duplicate prompt/enqueue during drain does not add executions or extend budget. Shutdown coverage should include close, EOF and SIGTERM during held execution, asserting no next delivery; shutdown-frame receipt remains best effort.
