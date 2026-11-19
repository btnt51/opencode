# M0.48.r01 pending move, rejection and terminal placement v1.0

Story 1-140. M0.44.r01–r08 accepted. Use exact accepted M0F06 terminal move and two unchanged pinned Core tests for missing pending/rejection observations.

- **MC01** Core accepts Session, directory, optional workspace and delivery. Successful return void and default steer. Source public HTTP success204. Relevant Core typed rejections cover missing Session and nonexistent, non-directory or unavailable destination. No caller input ID or separate move conflict envelope. Repeated pending controls are allowed.
- **MC02** Archived M0F06 op20 successful void, op76 enqueued steer move seq13, op78 delivered seq15, op79 moved seq16, op92 final destination. Same selected Session and generated control ID. Count durable identities once.
- **MC03** Selected Core test applies move immediately when source directory no longer exists. Confirms a pending move initially retains location, a repeated queued control, recovery after disappearance with unrelated synthetic input retained, and ability to enqueue move to current destination.
- **MC04** Selected Core test rejects an unavailable destination before admitting the move. It verifies typed error, unchanged original location and empty inbox.
- **MC05** Pinned Core exact two case filter on session-move.test.ts, two passes zero failures. Same SO wrapper and Bun1.4.2 within loopback-only owned namespace, 30s per test/180s outer.
- **MC06** Bind archival qualification and local authority/digests, focused source and runtime provenance, cleanup and canonical35/35. Independent final review. Zero production/test modifications. Ordering/cancellation, jobs, restart and other destination error runtime variants remain scoped separately.
