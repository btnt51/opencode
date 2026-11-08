# Bridge open classification — correction status

2026-11-09: candidate restores the retained OPEN01–03 contract. The frozen
bridge regression ran129 tests in1320.432s:128 passed; missing-module opening
returned INVALID_REQUEST/exit0 instead of fatal OPEN_FAILED/exit1. Root reproduced
the exact public reply before any edit.

The host now validates absolute plugin strings before construction while leaving
module existence/import failure to SDK construction. Existing-directory checks
and strict native CLI/Session plugin-file validation remain unchanged. Explicit
instances retain nonfatal INSTANCE_FAILED and unrelated-instance cleanup rules.

Validation:13 affected existing tests passed in82.722s; six additional public
missing-module checks passed across Promise/Effect/legacy and default/instance
opening; host typecheck exited0. Focused independent review found no defects.
No Rust rebuild or test expectation change was needed.

Evidence: rust/target/qualification/bridge-open-affected-r1.log,
bridge-open-all-modes.json and bridge-host-typecheck-open-r1.log. The old full
129-case result remains a failed historical run; this correction does not close
the broader Rust migration or pending M3D qualification.
