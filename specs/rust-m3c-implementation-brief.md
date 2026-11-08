# M3C execution joining and coalesced wakes — implementation v1.1

**Task:** Full process-local same-Session execution joining and coalesced wakes. Requirements **M3C01–07**. The accompanying [M3C Public Contract v1.1](rust-m3c-public-contract.md) is normative and must accompany this brief.

**Gate:** No writers before M3B acceptance and commit, followed by coordinator consistency review and approval of both M3C briefs.

**M3C01 — Coordinator.** Export the generic, typed-error callback API specified in the public contract. One Session owner spans startup, drains, cancellation cleanup and terminal settlement. Runs join outcomes; stopping owners refuse joiners until cleanup completes. Different Sessions remain independent. Coordinator handles are Send+Sync; operation futures are Send and register nothing until polled.

**M3C02 — Wakes.** Implement input/steer scope coalescing, the final eligibility recheck, and successor scheduling for late/failure-cleanup wakes. Joining alone never manufactures a wake. Preserve safe-boundary delivery and per-root budgets.

**M3C03 — Interrupt/waits.** Implement prompt interruption acknowledgment, captured-period settlement waiting, successor-following idle waiting, terminal-settlement interruption, and steer-only interrupt-with-resume. Cancellation must not abort cleanup or settlement. Dropping an accepted waiter never cancels ownership.

**M3C04 — Native interfaces/transport.** Evolve experimental readiness versions and existing resume/prompt/interrupt behavior. Add wake, awaitIdle, active/isActive and period lifecycle events. Support nullable history-only roots, including forced empty-history execution. Implement eight outstanding wait-class commands with control/admission capacity preserved. HTTP disconnect relinquishes its wait slot when observed while retaining intent; JSONL EOF/signals retain bounded shutdown.

**M3C05 — Bounded observer.** Retain `session.drain` as the specified correlated observer that may attach while owned/pending. Count future eligible inbox-root starts only. Its limit cannot extinguish independent run/wake intent. Persist selected observer progress and original correlation; overlapping observers return CONFLICT.

**M3C06 — Scheduler/recovery.** Queue recorded starts at capacity, with recovery priority. Native ownership includes queued reservations; selected periods alone consume execution slots through cleanup/settlement. Preserve old physical/logical profiles, recovery policy checks, attempt budgets, deadlines, root counters and observer progress. Claims cover selected busy periods, not individual successful roots.

**M3C07 — Delivery/checks.** Production ownership: `rust/cli/src/**`, including `lib.rs` and a suitable coordinator module; necessary pinned manifest/lock updates only. Tester owns only paths explicitly listed in its brief. Coordinator owns contracts/docs/CI. Preserve others' edits.

Technical authority: Core `run-coordinator.ts`, `execution.ts`, and runner/inbox behavior. Native immediate replies, owned-session BUSY checks, task-abort interruption and root-level claim release require substantive changes. HTTP currently retains dispatch slots until replies. V2 force=true reaches a normal model span even with empty history.

Acceptance: independent callback race tests, JSONL/HTTP tests, retained qualification with explicitly revised obsolete assertions, Rust1.85.1 fmt/locked-offline check/Clippy-Dwarnings/tests/release, root `bun run check`, independent review and commit. Opaque compatibility fixtures require an approved producer plan and the preserved qualified M3B binary; routine CI uses committed bytes only. No paid calls/user data.

Continuation/compaction, jobs, Location/plugin compatibility, complete V2 wire parity, full M0/M2/M3 and migration completion remain obligations beyond this deliverable.
