# Implementation brief v1.0 — 1-153 / M0.46.r05

- **FK01**. Prerequisite M0.46.r02. Reuse accepted Original M0F runner v1.3 at baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and full report SHA df7b43ca7586d668fe7fc5f142e8c541cd60758870b5ea8fdaff4fb9ffc8938a.
- **FK02**. M0F05 operations 2/7/20/24/30 establish A then B. Fork31 cuts before the first User message. Lists32/33 both show B and child primary request38 uses B.
- **FK03**. Operations45–48 show independent child and parent edits. Child context44 has no earlier api/test chronological update, consistent with the very early cutoff.
- **FK04**. The archive leaves copied update history unresolved. The unchanged Core test “seeds a fork with the parent's newest instruction values” establishes First/Initial, Second/Changed and Third/Latest and cuts before Second. Child initial/current map to Latest. Its primary request has baseline Latest and chronological Changed, without a new chronological Latest. Event replay preserves current Latest.
- **FK05**. Select exactly that test from pinned Core test/session-runner.test.ts with Bun 1.4.2 and the accepted isolated test harness. Require one pass, zero failures, natural exit, scoped cleanup and unchanged input hashes. Replay proves reconstruction in this selected case.
- **FK06**. Save archive projection and the separate focused receipt under specs/evidence/rust-m0r5-instruction-fork/. Bind canonical checks and independent review. Production and unchanged Original test paths stay outside the write scope.
