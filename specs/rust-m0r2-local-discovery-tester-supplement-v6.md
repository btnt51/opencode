# Public tester supplement v6 — LOCAL01–06

Four scenarios/17 first-cycle requests unchanged. Read the exact public-operation-
supplement-v6 schema and callable contract. Persist records on success AND failure
before throwing/deleting roots; primary operation error stays separate from cleanup.

Always finalize registered child before evidence copy/root removal,including SIGTERM/
SIGINT through bounded owned-group TERM/KILL/reap. Record actual wait/exit observations;
PID alone is insufficient. Stage receipts preserve stdout/stderr,exit/result,timestamps,
current hashes before assertion. Check mode stays host-safe,no target/network proof.

Regressions use documented actual run_case boundary: real setup collision,simultaneous
operation/cleanup failures,prior-error preservation,never-created/expired-deadline roots,
real parentSIGTERM/SIGINT with owned active process. No filesystem/SDK/clock mocks.

Fresh strict typing for new runner output. Preserve old observations with their scope;
new stop/refusal/exit/reap facts require the unchanged four-scenario operation. No
retroactive inference from earlier output. All existing namespace/deadline/immutable/
first-failed-gate requirements remain. Reservedattempt6 CLI --check --attempt6 and
--run --attempt6,with fresh immutable namespaces and no prior artifact mutation.
