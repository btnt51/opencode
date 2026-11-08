# Missing cancellation parity — qualification

2026-11-09: CANCEL01–03 accepted within the experimental JSONL/HTTP contract.
For an existing Session, cancelling a globally unknown valid item ID succeeds
with null and performs no mutation or wake. The ID remains available for later
admission. Unknown Sessions, malformed IDs, other-Session ownership, delivered
items, missing updates and actual cancellation tombstones retain their specified
errors and behavior. Paired M2E briefs v1.1 explicitly supersede the previous
unknown-item cancellation expectation; protocol remains m2a/2.

Production change is a three-line early return in agent/execution.rs. Public
coverage includes no reservation, repeated cancellation, restart, other-Session
admission, queue preservation, update controls and authenticated HTTP forwarding.
An observer-fixture race was corrected by using a fresh Session and awaiting idle
before checking delivered-update conflicts; prior failed runs remain failed.

Evidence in rust/target/qualification:

- missing-cancel-update-affected-r3.log: 1 test passed, 7.182 seconds.
- missing-cancel-public-suite-r2.log: 18 tests passed, 196.632 seconds.
- missing-cancel-rust-tests.log: all 36 workspace tests passed.
- Formatting and all-target Clippy with warnings denied passed (Clippy 7.03s).
- m0e-cancel-bun-check-r3.log: canonical root check, 35/35 tasks passed.
- m0e-c06-fixed-cancel-r1.json: four supported clauses passed.
- m0e-all-compare-fixed-cancel-r2.json: 20 passed, zero failed, 14 predeclared
  blocked; expected exit3 for incomplete parity.

Focused independent review found no blocking defects. Minor coverage gaps remain
in explicit JSONL null and event-silence assertions; HTTP asserts exact null.
The full M0E independent suite, benchmark and broader M3D recovery qualification
remain open. No full migration milestone is closed by this correction.
