# Public Instruction blobs and baseline receipt v1.0

Story 1-146/M0.46.r02. Read-only approved source observation and selected test receipt. Raw source/logs opaque. No application execution by auditor.

- **BH01** Exact archived M0F03.op9 hashes for nested object key reordering equal 23ac8e4951da7307878cf771b3a98a022801498ac1163de57d04c2b9048e6cfe. Swapped array order changes to 3e543155003e8b1a236feeb3ccddb2cb87f32c8ca5920e78d37cc430267d0d35.
- **BH02–03** BH-STORAGE records exact persisted initial/retired/changed hash→value, initial metadata and no reread. Initial identities retained, current changes and removes retired.
- **BH04** BH-REUSE same unchanged value produces no delta, event or new blob; actual selected assertion scope only.
- **BH05** One exact bound `bun test --timeout 30000 --test-name-pattern FILTER test/instruction-state.test.ts` from pinned Core. FILTER is joined exact names `commits initial metadata and changed and removed deltas without rereading sources` and `keeps no-op observations free of events and blobs`. 2 pass, 0 fail, exit0/reap, no signal or timeout, loopback scope and owned-root removal.
- **BH06** Verify archive/source binding, input identities unchanged, exact argv/cwd and log/lifecycle hashes with canonical35/35. No broad cross-source on-disk, epoch, unavailable, restart or Rust parity claim.
