# Implementation/coordinator addendum v1.5-A1

M0-R1-CLI-AUTH. Contract remains 1.5; existing AUTH01–AUTH06 expectations,
frozen inputs, production, primary briefs and historical evidence stay unchanged.
Tester owns only rust/e2e/tests/cli-auth/**. Root runs applications and tests.

- AUTH05-ALIAS: E02 successful JSON compares against validated case-local alias A,
  never the unresolved placeholder. Retain independent alias origin/confirmation,
  complete inventory and exact two-space formatting/final LF. Valid generated IDs
  pass; mismatches and literal unresolved tokens fail.
- AUTH06-ANCESTRY: v1.5 inherits v1.4 generation-aware auxiliary ancestry. Every
  association reaches its referenced CLI/server actor through evidenced parentage
  keyed by complete host generation (pid,start_identity). Reject orphan, cycle,
  missing link and conflicting generation; accept valid multilevel chains with
  distinct owner/child generations. Remove test-owned version bypasses.
- AUTH06-AGGREGATION: malformed action JSON in a structurally usable report is a
  recorded case/action failure. Continue independent later actions, cases and
  cleanup checks. Invalid prerequisites cannot yield passing dependent checks.
  Every mandatory failure keeps overall qualification failing.

Add synthetic positive alias and multilevel ancestry cases, orphan/cycle/missing
link rejections, early malformed JSON plus later independent failure and cleanup
failure. Report applicable public case/action IDs and check categories. Entirely
unparsable report documents may fail before action assessment. Root runs focused
then required checks; reviewer receives both addenda and final affected diff.
