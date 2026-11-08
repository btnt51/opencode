# M3C execution joining and coalesced wakes — implementation v1.3

**Task:** Full process-local same-Session execution joining and coalesced wakes; stable requirements **M3C01–07**. Accompany this brief with [M3C Public Contract v1.2](rust-m3c-public-contract.md).

**Revision gate:** Coordinator approval precedes dependent edits. Existing baseline, ownership and qualification gates remain.

**M3C01 — Shared production coordinator.** Export the documented generic typed-error API. Native selected execution must compose through this production coordinator; do not maintain an independent selected-period coordination engine beside the callback-tested implementation. Centralize selected ownership, joining, wake coalescing, stopping, cancellation and settlement. Native adapters may retain queued capacity reservations, transport correlation, durable checkpoints and observer metadata. Preserve native ownership reporting for queued reservations.

One owner spans startup, drains, cleanup and settlement. Runs join outcomes; accepted-interruption stopping periods refuse joiners until settlement. Ordinary failure settlement remains joinable. Different Sessions remain independent. Preserve Send/Sync, Tokio and lazy-future guarantees.

**M3C02 — Wakes.** Preserve input/steer coalescing, final eligibility checks and late/failure-cleanup successors. Joining creates no wake. Preserve safe-boundary delivery and root budgets.

**M3C03 — Cancellation/waits.** Preserve prompt acknowledgment, captured-period settlement waiting, successor-following idle waiting and steer-only interrupt-with-resume. Retained CancelSignal clones remain truthful after completion and handle destruction: normal success/failure never becomes cancellation; `cancelled()` completes only when cancellation is true. Dropped waiters do not cancel ownership.

**M3C04 — Native interfaces/transport.** Preserve approved versions, commands, events, nullable forced roots, eight wait slots and reserved control/admission capacity. HTTP disconnect relinquishes its observed wait slot without cancelling intent; JSONL EOF/signals retain bounded shutdown.

**M3C05 — Observers.** Preserve attachment while owned/pending, future inbox-root attribution, exclusion of existing/nullable roots and mid-root promotions, overlapping-observer CONFLICT, independent intent continuation and durable correlation/progress.

**M3C06 — Capacity/recovery.** Queue recorded intents with recovery priority. Selected periods retain capacity through cleanup/settlement. Preserve old physical/logical claims, bounded frontiers, counters, deadlines and qualified recovery behavior. Claims span selected busy periods.

**M3C07 — Delivery/checks.** Production owns `rust/cli/src/**` and necessary pinned manifest/lock changes. Tester owns its specified test/fixture paths; coordinator owns contracts/docs/CI. Preserve others' edits.

Require public callback and native JSONL/HTTP qualification, retained suites with explicitly superseded assertions, Rust1.85.1 fmt/locked-offline check/Clippy-Dwarnings/tests/release, root Bun check and independent review. Review must establish that native execution uses the callback-tested production coordinator. No paid calls/user data.

Continuation/compaction, jobs, Location/plugin compatibility, full V2 wire parity and remaining migration obligations stay open.


## M3C07 delivery amendment — v1.3

All v1.2 behavior, production ownership, exclusions and acceptance criteria remain
unchanged. Tester additionally owns only the native HTTP readiness assertion in
`rust/e2e/test_m2c_live.py::test_native_provider_cap_is_exact_and_default_is_unchanged`:
expect `m2b/2` instead of `m2b/1`, already required by the normative public contract
v1.2. No production change is authorized by this amendment. Require focused public
validation and actual result reporting before qualification.
