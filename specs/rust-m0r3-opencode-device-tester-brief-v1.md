# Public tester brief v1 — M0.32.r03.provider-opencode.device

Plan first. Own only rust/e2e/tests/opencode-device-lifecycle/; not alone, preserve
others. Read public-operation-v1/v1a and public-supplement-v1a/v1b. No production/helper/
other-fixture source inspection. Documented imports/calls/bytehashing are allowed;
no introspection or globals/dependency edits.

Six fresh real Core application processes against owned HTTP Console:
OC01 pending→success, exact saved/active state, validresolve no HTTP, expire+rotate;
OC02 device500begin failure; OC03 access_deniedfailedstatus; OC04 unknownorgfailed;
OC05 login thenrefresh500, exact expiredstoredvalue retained; OC06 invalidverificationURL.
Counts7/1/2/4/6/1=21. Exact wire/store/errors/timestamps in appendices. Never fetch
verification URL or invoke model. Expected failures are observations, not operationError.

Selected accepted process/watchdog/parent APIs only; independently validate Console
result/wire/store. Do not call EXTERNAL case-specific run_case/validate_result.
Actual graphdispose≤10s, then receiverstop and real TCP ECONNREFUSED. Normal child
exit/reap/root removal; child45/native270/overall300. Keep partial records and separate
primary/cleanup errors. Cleanup applies on typedfailures/defects/interruption.

CLI --check --attempt N and --run --attempt N, positiveN, immutable separated evidence.
Check is host-safe; run needs currentmatchingPASS and fresh private namespace proof.
No installs/stores/helper edits. No new genericcapture framework/probes without missing
behavior. Coordinator runs strict/parse/hash/readiness/native/canonical/review gates
AFTER both owners freeze; firstfailureSTOP. Do not execute checks/tests/parses/targets
until coordinator instruction. Finish own-file review and report actual paths/hashes.
