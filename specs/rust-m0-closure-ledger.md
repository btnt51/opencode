# Full M0 closure ledger — 2026-11-09

Full M0 remains OPEN. The baseline is
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Authoritative implementation
and inventory paths are in rust/target/continuation-worktree. Qualification
artifacts are retained under the main workspace rust/target/qualification.
The requirement groups below preserve the original migration scope.

| ID | Existing evidence | Remaining acceptance evidence |
| --- | --- | --- |
| M0-R1 Inventory | baseline.inventory.json; baseline.behavior.json has954 features | Behavior enumeration_complete=false;4779 unresolved entries. Complete provider/media inventory, CLI flags/errors, legacy contracts and platform matrix. Registry currently marks all954 baseline features planned; newer evidence needs exact links. |
| M0-R2 Transports | M0C declaration reconciliation; M0D136 auth boundaries, info and initial SSE | Domain results/errors, custom WebSocket/RPC/forms/PTY/ACP semantics and actual consumer scenarios. Route declarations do not establish behavior. |
| M0-R3 Session | M0E34/34 admission clauses; M0F29 passing Instructions clauses and1 required unproven; accepted M0G10 execution/retry/restart clauses | Complete execution/retry/restart matrix, compaction/controls/jobs and outstanding Instructions runner evidence. Native20pass/14blocked admission comparison is a separate target result. |
| M0-R4 Data | Schema/migration source inventory | Real versioned datasets, imports, unknown/corrupt schemas, WAL backup and rollback preserving newly confirmed writes. |
| M0-R5 Plugins | Accepted M1 bridge and declared public surfaces | Current and legacy plugin corpus, all domains, selected instances, scope/lifecycle behavior and SDK/Workerd baseline evidence. Bridge readiness does not qualify every domain. |
| M0-R6 Security and fork features | Source/test references | Public negative sandbox/network/environment cases, /goal completion and blocked behavior, Telegram and per-destination proxy baseline corpus. |
| M0-R7 Measurements and delivery | Four basic startup/list benchmark lanes in M0E qualification | Session latency/throughput/cancel/recovery/memory baseline; platform/install/update/stop/rollback behavior and numerical performance gates before M2 acceptance. |
| M0-R8 Traceability | Partial closures and explicit status documents | Reconcile exact evidence with requirements, retain missing/unproven outcomes, complete required reviews and repeatable checks. |

Sources: rust-migration.md, rust-m0-implementation-brief.md,
rust-m0b-implementation-brief.md, rust-m0c-status.md, rust-m0d-status.md,
rust-m0e-closure.md, rust-m0f-closure.md and rust-m1-closure.md.
The count of unresolved registry entries is not a count of product bugs.

## Next executable deliverable

M0G is accepted for its declared reference profile (rust-m0g-closure.md): normal completion,
pre-output503 retry and active SIGKILL/reopen recovery, using real public SDK/HTTP
and owned deterministic provider fixtures. Derive the exact public profile from
the pinned baseline and existing observations; do not invent recovery semantics.
Prior reference artifacts ni-reference-retry-r7 and ni-reference-boundaries-r3
can seed scenario design but do not replace full independent qualification.
Next required gap: M0F03 durable unavailable-source integration under full
loaded-source provenance. Its next profile requires settled paired briefs and
independent qualification; the existing v1.2 required-unproven result is unchanged.
No new native M3 feature is part of these baseline deliverables.

## Evidence boundaries

The newer ni05-baseline-r2 permission-denial observation may address part of
M0F03 only after its exact profile, provenance and observations are reviewed.
Do not silently relabel the accepted M0F v1.2 required-unproven result.

This ledger is a closure worklist, not acceptance of any missing requirement.
Full M0, M2 and M3 remain open; M0–M8 are unchanged.
