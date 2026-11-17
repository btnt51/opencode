# Implementation supplement v4 — LOCAL01–06 root recheck

Four/17 and v3 allocation table unchanged; production NONE. Implement history in
actual normal finalization,carrying successful allocation to cleanup. CLI/naming/
assertion changes alone are insufficient. Adopt preserved partial3 inputs without
assuming completion; retain unsuccessful handoff review/snapshots,typed inputs/tests.

Deterministic retained-root regression: real temp root/file,already-expired absolute
cleanup deadline; actual finalizer reports deadline failure,allocated:true,removed:false,
root remains,no deletion process after deadline. Test then uses fresh bounded budget
to clean fixture. No permission tricks,filesystem/SDK mocks or new framework. Normal
runtime still fails if eligible root cleanup fails. Reserve4 before continuation;
current regressions/readiness,isolated operation,canonical/review; first failure STOP.
