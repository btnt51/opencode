# TESTER BRIEF v1.0.5 — M0.17: finite models reference

Plan first; own only tests/cli-models/test_models.py. No production/helper/private-storage inspection. Public companions specs/rust-m0r1-source-runtime.md and specs/rust-m0r1-session-delete-tester-brief.md v1.0.2 helper operations ONLY.

Module-import test_mcp_list; compose TestMcpList, register cleanup before setUp(). profile_roots={"empty":inner.root/"project"}; bootstrap same Path without mkdir; configure/install once. Parent environment supplies complete source-preflight argv/P/runtime. Persist each preflight before assertions; require stopped/version outputs.

Helper keys: process_started,exit,stdout,stderr,timed_out,reaped,signal,elapsed_seconds,completed_monotonic,completed_at_utc. Preserve inherited evidence/cwd, add models namespace.

Create owned catalog {}+LF; set inner.environment["OPENCODE_MODELS_PATH"] before service start, fetching disabled. Seeded cwd manually receives approved runtime bytes/projection. Its opencode.json:

- model models-z/omega.
- Providers inserted models-z then models-a; package @opencode/ai/providers/openai-compatible, settings {apiKey:"synthetic-models-key",baseURL:OWNED_ORIGIN+"/v1",transport:"http"}.
- models-z.models: omega; models-a.models: beta then alpha.
- Each model capabilities {tools:false,input:["text"],output:["text"]}, limit {context:65536,output:256}.

Counter makes no external calls; any received provider request is recorded and fails zero-inference requirement.

Owned service: documented hostname127.0.0.1/nonzero reserved port/password mcp-list-test-password setters/start. Hold port through setters, release before start; mark service possible beforehand. HTTP Basic username opencode.

Four CLI calls:

1. Bootstrap: P models --server U.
2. Seeded cwd: P models --server U.
3. Seeded cwd: P models --standalone.
4. P models --server REFUSED_URL; keep owned socket bound/not-listening throughout.

Explicit-server env OPENCODE_PASSWORD=mcp-list-test-password.

Before warmed cases activate GET /api/integration?location%5Bdirectory%5D=DIR, then plugin inventory config provider active/no failed plugins. Accepted valid503 retry bounds apply. GET /api/model same query -> {location:{directory:DIR,...},data:[ModelInfo...]}. Empty data empty; seeded IDs exactly three models; enabled/capability/limit fields match, extras allowed. GET /api/model/default selects models-z/omega. Recheck after CLI.

Expected seeded output exactly models-a/alpha+LF, models-a/beta+LF, models-z/omega+LF, exit0/empty stderr. Empty emits zero bytes. Capture settles all exact oracles/refused diagnostic/standalone before final writing GO.

Do not activate/discover standalone HTTP. Desired standalone all three; incomplete is disclosed FUNCTIONAL FAILURE, not silent success.

Bootstrap/seeded/catalog bytes unchanged; zero provider requests; /api/session inventory empty; /api/session/active {data:{}}; stable /api/info. Record launch intent before runner, root owns OS witnesses. CLI30s/HTTP10s/setup/service90s/poststop10s; bounded fallback/fixture shutdown. One stdlib unittest/four calls from e2e; root executes checks/audit/review. All original JSON/streams/config private/hash-bound, separate sanitized publication.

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
