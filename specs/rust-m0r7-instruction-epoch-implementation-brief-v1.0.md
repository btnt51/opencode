# Implementation brief v1.0 — 1-157 / M0.46.r07

- **IE01**. M0.46.r03 accepted. Verify already accepted Original M0F runner v1.3 and pinned full-r1 report, exact scope M0F04 and M0F07. No new run.
- **IE02**. Successful compaction: submit M0F04.op34. Actual request35 has baseline A, chronological B and compaction trigger. Ordered event64 started and event66 ended. Request73 resumes from replacement, uses baseline B and no old chronological B.
- **IE03**. Failed compaction: request91 retains baseline B with chronological C. Control100 reaches provider101 returning HTTP400. Events155/156 mark started then failed with provider.invalid-request, tied to that control. Next request163 still uses B, prior replacement and exact chronological C.
- **IE04**. Revert stage/clear: M0F07 operations31/32 and durable effects80/81. Request37 keeps A with the same chronological B. Verify original target and subsequent cut remain linked.
- **IE05**. Revert stage/commit: ops45/46 target the same message, durable event92 commits to it. Fresh request51 uses current B as baseline, preserves historical frozen B, and excludes the rolled-back messages. Initial event95 records B with no new chronological text. Archived reopen observations repeat the committed/reset event identities.
- **IE06**. Store operation provenance, compact sanitized wire projection, exact event types/order/digests, accepted cleanup and canonical + review. Scope only these observed transitions and public epoch behavior; no inference about a database epoch field or other strategies.

Documentary evidence paths specs/evidence/rust-m0r7-instruction-epoch/. Application behavior and test sources remain unchanged.
