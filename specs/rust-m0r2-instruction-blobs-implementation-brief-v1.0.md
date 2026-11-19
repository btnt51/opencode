# M0.46.r02 content-hashed Instruction blobs and initial values v1.0

Story 1-146. M0.46.r01 accepted. Combine accepted M0F03 op9 hash behavior and two unchanged Original Core focused tests of physical persistence.

- **BH01** Accepted final M0F runtime canonical hash observation. Object key order including nested members does not change SHA256. Array order changes hash.
- **BH02** Exact selected Instruction-state commit test persists value blobs for initial, retired and changed, with corresponding hashes. Uses captured values without rereading producers. Initial metadata exists without chronological text.
- **BH03** Initial values retain both original hashes while current points to changed and removes retired. Previously accepted first request assembly remains a separate observed lineage.
- **BH04** Same source value no-op yields empty delta and no new event/blob, before and after state unchanged. General cross-source storage dedup is source-derived only.
- **BH05** One exact two-test batch in pinned Core instruction-state.test.ts. Bun1.4.2, 30s per test, 180s outer. Existing SO wrapper and actual owned loopback isolation. 2 pass and 0 fail.
- **BH06** Bind old archive and new test receipts with stable inputs, raw log identities, root cleanup, canonical35/35 and independent review. No app or test code changes. Future chronological/epoch/fork/move/unavailable scenarios are separate.
