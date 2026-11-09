# Migration closure order — 2026-11-09

The original M0–M8 scope and acceptance gates in rust-migration.md remain
unchanged. M1 is accepted; whole M0, M2 and M3 remain open.

Finish the existing qualification runs and preserve their evidence without
adding new M3 behavior. The next implementation deliverable must address an
explicit remaining M0 requirement. Close full M0 before accepting M2, then
close M2 before resuming new M3 functionality. Any necessary cross-stage work
must identify the earlier requirement it unblocks and its limited scope.

## Verified existing candidate evidence

Candidate release SHA256:
`c9766f05bbf4eeee704d9d589af70e44e4662f6a97b06875de99b40a517e99a6`.
Evidence resides under rust/target/qualification in the main workspace.

- ni-release-bridge-r1: terminal exit0,129/129 tests,985.562s;
  before/after binary hashes match.
- ni-release-jsonl-r3: terminal exit0,1/1 test,10.245s unittest time;
  source test SHA2567866a8418d686251e80f8f034aedb1fd6a896db81a9e0db3ab46efb714854997;
  before/after source and binary hashes match.
- ni-release-retained-full-r7: process handle75482 confirmed live after these
  results; no successful qualification claimed until a terminal result exists.
- ni-release-final-suite-r1: terminal exit0,19/19 tests,329.332s unittest
  time; source and binary hashes unchanged. This covers the declared existing
  Instructions and HTTP suites; final independent review remains required.

These checks qualify only their declared scenarios. They do not close M0,
M2, M3, all plugin compatibility or the migration. Historical failed runs remain
failed evidence. Runtime validation uses isolated local state and loopback
fixtures, without external model requests.

## Next gate

Audit all original M0 requirements against committed inventories, reference
corpora, actual artifacts and outstanding cases. Produce a requirement ledger
and paired briefs for the next executable missing baseline deliverable. The
ledger must retain missing and unproven cases; a registry entry or a narrow
passing corpus is insufficient evidence for whole-domain acceptance.
