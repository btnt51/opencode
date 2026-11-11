# IMPLEMENTATION BRIEF v1.0.5 — M0.17: finite models reference

Requirements: MODELS01 empty catalog; MODELS02 configured catalog; MODELS03 standalone; MODELS04 refused endpoint; MODELS05 evidence/cleanup.

Four CLI cases: warmed empty explicit server; warmed configured explicit server; configured standalone; refused explicit server. Two local parameters: standalone/server. No production edits or inference calls.

CLI lists its current snapshot as sorted providerID/id lines; empty snapshot emits nothing. There is no provider selector/format flag. Explicit-server locations can be activated publicly before listing. Standalone has no public lease endpoint; do not discover private credentials or omit that required case.

Fixture: owned models-dev file {}+LF through OPENCODE_MODELS_PATH, fetching disabled. Preserve bootstrap empty configuration. Separate owned seeded cwd has two local providers/three models in reverse insertion order, defaulting to the last-sorted model. Built-in OpenAI-compatible package, synthetic key, one owned HTTP origin. Minimal counter records unexpected requests; none expected.

Tester owns only C/rust/e2e/tests/cli-models/test_models.py including narrow counter fixture. Frozen TestMcpList/runtime unchanged. Root owns capture/publication/qualification/OS/Git.

Root captures all four cases after warmed gates. Settle success/error streams and standalone snapshot before final assertions. Desired standalone is complete configured catalog; empty/partial is FUNCTIONAL FAILURE, retained as reference characterization with explicit M6.12 target obligation, not native parity.

Acceptance: empty output; configured full sorted output independent of default; public catalog/default checks before/after; faithful standalone characterization; genuine refused endpoint error. Session inventory/active map empty, no inference/config mutations. Root independently observes standalone descendant cleanup; tester does not inspect processes.

Bounds: CLI30s, setup/readiness90s, HTTP10s, service90s, post-stop/standalone-cleanup10s, bounded fallback/shutdown. Persist every result before assertions; retain partial failures. One focused unittest/four calls, plan first, tester AST only; root runtime/canonical Bun/cleanup audit/review. Originals private/hash-bound with separate recursively sanitized publication.

Both parameter residuals retain original variants under M0.29 with exact-use bindings. Handler totals803/166 after acceptance;969 IDs/wholecommands0. Broader standalone/errors/globals/platform/native open; RUN09 unchanged.

## v1.0.1 — captured oracles and public operations

R2 completes initial capture, not independent acceptance. Final writing may proceed; preserve R1 postcheck failure. Four cases/two parameter residuals unchanged.

EMPTY: exit0/zero stdout/empty stderr. SEEDED: exit0/empty stderr/stdout exactly `models-a/alpha\nmodels-a/beta\nmodels-z/omega\n` (\n denotes LF). STANDALONE captured exit0/zero stdout/empty stderr. REFUSED: exit1/zero stdout; ANSI-stripped stderr contains `Could not reach server at REFUSED_URL`, no full prefix/trace assertion.

STANDALONE reference accepts ONLY empty or exact complete three-line output. Empty is FUNCTIONAL FAIL, complete is functional PASS; other output fails characterization. Preserve captured failure even if a later call is complete. **MODELS06 under M6.12 remains OPEN:** always complete configured standalone output without private endpoint discovery. Reference/native success are distinct.

Other3 cases use _run. Standalone alone permits narrow Popen/communicate30s; persist PID/argv/cwd/process_started and register cleanup BEFORE waiting. Produce standard result fields/timestamps, sticky timeout, actual reap/signal/fallback facts, fallback waits2s each. Late exit0 after timeout fails. Root alone witnesses descendants.

Bootstrap installs once without pre-mkdir. Seeded runtime manually copies supplied exact bytes/hashes/dependency projection. Before service start write owned catalog {}+LF and set OPENCODE_MODELS_PATH, fetching disabled. Keep project config enabled; no inherited project-disable/config overrides. Preserve bootstrap/seeded/catalog bytes.

Complete parent source-preflight argv then P --version, each30s. Save before assertions; require started/reaped/no timeout/no signal, exit0, respectively stopped+LF/opencode vlocal+LF, empty stderr.

HTTP Basic opencode:mcp-list-test-password. GET /api/info200 or retryable503 has flat health: version local, positive stable managedPID, URLs containsU, paths.tmp string; extras allowed. One90s window, HTTP≤10s/remaining. Unexpectedstatus (including502), malformed/transport fails.

Activate each managed location /api/integration?location%5Bdirectory%5D=DIR: maximum5 attempts/10s each/200ms spacing, retry only complete503 object code service_starting/service_stopping. Then /api/plugin samequery, location/data envelope, config provider active/no failed entries.

/api/model: {location:{directory:DIR,...},data:[FULL_MODEL_INFO...]}; exact declared ID set, enabled/capability/limit fields, extras/order allowed. Seeded /api/model/default same envelope, FULL selected ModelInfo with providerID models-z/id omega/modelID omega, not thinref. Recheck afterCLI. FullModelInfo may contain credentials: original private/hash-bound, safe public summaries/projections only; no Authorization values.

/api/session?parentID=null&order=desc&limit=20 dataempty; /api/session/active {data:{}}; stable managedidentity, zero providerrequests, boundedcleanup. No inbox when no sessions. Existing checks/publication/residuals unchanged.

## v1.0.2 — public plugin inventory identity

GET /api/plugin?location%5Bdirectory%5D=ENCODED_DIR returns {location:{directory:ABS_DIR,...},data:[{id:"opencode.config.provider",state:{status:"active"},...},...]}. Extras/other entries allowed. Match entry.id, not package/name. Require that entry.state.status==active and no entry.state.status==failed. Package string is config, not inventory identity. No scenario change.

## v1.0.3 — public data/setup distinctions

Targeted owned-test edits only; four cases/helper/production ownership unchanged. Complete static review before runtime.

- Top-level config key **providers** (plural); provider keys models-z/models-a, nested model IDs omega/beta/alpha. Existing package/settings/capabilities unchanged.
- ModelInfo fields separate: {providerID:"models-a",id:"alpha",modelID:"alpha",...}. Only CLI combines providerID/id.
- Recognized exit0/empty standalone is reference characterization, functional FAIL. Record MODELS03 verdict/open MODELS06 separately, CONTINUE REFUSED/state/cleanup. Do not later demand fulloutput for recognizedempty. Unexpectedoutput/lifecycle fails.
- Finalize counter origin/config bytes BEFORE before-snapshots; compare declared bootstrap/seeded/catalog files, not entire runtime tree.
- Set **inner.service_maybe_started=True BEFOREstart**. Frozen cleanup supplies publicstop/stopped witness within10s afterstop returns; retain outcomes. Counter cleanup proves bounded listener/worker termination.
- Info200/retryable503 use flat version,pid,urls,paths.tmp; integration503 uses lifecyclecode. Existing deadlines/retry restrictions remain.
- Preserve known HTTPstatus/available bytes before readfailure, including IncompleteRead.partial and HTTPerror response partialreads; partial is notcomplete.
- EVERY CLI/service/preflight requiresstarted/reaped/no timeout/expectedexit/nosignal/assignedbound. Stickytimeoutfailure. Standalone records actualterminate/kill/reap/partialstreams, notinferredactions.

All originals private/hash-bound. No new scenario/framework/weakened state/catalog oracle.

## v1.0.4 — actual configuration evidence and open target

Save ACTUAL bytes of bootstrap/opencode.json, seeded/opencode.json and owned empty models catalog beforefourCLIcalls and againafterallfour BEFOREcleanup. Private rawbyte artifacts withpath/byte-length/SHA256 records; never reconstruct fromconfigobjects. Runtime-file hashes separate.

MODELS06 remains OPEN underM6.12 regardlesslater source functionalPASS; source alone neverqualifiesRusttarget, preserveknowncounterexample. Existingrequirements only; no scenario/behaviorchange. PreserveR1observedPASS, repeat sameprofileR2 forfinal evidence.

## v1.0.5 — exceptional evidence reliability

Existingrequirements/fourcases unchanged; no observedapplicationfailure. Persist availablepartialstreams/stickytimeout BEFOREtermination. Independently recordactualtermination actions/results/errors/reap/streamclosures; onefailedstep cannot skipremainingcleanup oreraseoriginalfailure. HTTPerror-body reads retainknownstatus/timing/availablebytes/readfailures includingordinaryI/Otimeouts beforepropagation. Rootpublication recursivelyprotectsALLdiagnostic streamaliases, includingpartial/initial-timeout fields; originalsprivate/hash-bound. Targetedowned-test/staticcorrection, repeatsamefullR3; preserveR1/R2, standalonefunctionalFAIL/openMODELS06. No faultinjectioncase/framework.
