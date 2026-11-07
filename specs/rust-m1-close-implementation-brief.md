# Implementation brief v1 — M1-CLOSE

Task: document evidence-based M1 bridge-readiness acceptance.

M1CLOSE-01: Accept only after final M0B seven-test run and affected review pass.
Otherwise keep provisional status and the exact failure. Use actual reports and
separate evidence groups; do not double-count repeated focused subsets.

M1CLOSE-02: Explicitly date and explain sequencing refinement: accepted M0
declaration foundation supports M1 bridge investigation; full M0 behavioral and
performance baseline remains open and mandatory before M2 acceptance. Beginning
M2 implementation is different from accepting it. Do not mark full M0 complete.

M1CLOSE-03: Evidence groups: 124 bridge tests, five bootstrap tests, two real TUI
plugin tests, six capture tests and 69 retained TUI checks, 35 canonical tasks,
local Rust/type/lint checks and reviews. M0B: seven public CLI tests, 954 indexed
features, 4,779 explicit unresolved entries, zero qualified registry rows and
actual three-sample basic measurements. These do not prove full behavior parity.
Remote CI is unobserved. Native/Workerd architecture retains TS hosts until M6
prototypes pass. Keep all downstream compatibility/security/data/platform gates.
No Rust Session Core or complete plugin compatibility claim.

M1CLOSE-04: Coordinator owns docs only: specs/rust-m1-closure.md,
specs/rust-migration.md and rust/README.md. Preserve historical evidence; current
status must be unmistakable. Verify consistency and report links. No code, tests,
agent settings, providers or dependency changes.
