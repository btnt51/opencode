# Public acceptance brief v1.0 — 1-153 / M0.46.r05

- **FK01**. Verify accepted Original M0F runner v1.3 with frozen report SHA df7b43ca7586d668fe7fc5f142e8c541cd60758870b5ea8fdaff4fb9ffc8938a and accepted lifecycle cleanup.
- **FK02**. The archived scenario updates A to B and forks before the first User message. The parent and fork both list B and the fork uses B in its primary request.
- **FK03**. Afterwards the fork shows “child only” and the parent “parent only”. The early fork has no prior chronological update for api/test.
- **FK04**. Verify one selected case with parent sequence Initial, Changed, Latest and cutoff before Second. The fork starts with Latest, its next request contains baseline Latest and copied chronological Changed, and no new chronological Latest. Replay retains the latest current value.
- **FK05**. The coordinator selects “seeds a fork with the parent's newest instruction values” from the pinned Core test/session-runner.test.ts via bun test, with per-test 30s and outer 180s limits. Expect one pass, zero failures, exit zero, complete reap and private owned-root cleanup.
- **FK06**. Inspect the operation mapping and hashes in the archive projection and the selected-test receipt, plus canonical and independent review results. Distinguish copied history from newest baseline and distinguish event replay from process restart.
