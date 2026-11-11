# TESTER BRIEF v1.0.4 — M0.14 finite serve reference

Plan FIRST; own ONLY tests/cli-serve/test_serve.py. No production/helper implementation/private storage inspection. SERVE01–05 correspond to five cases below; SERVE06 evidence/cleanup applies throughout.

PUBLIC companions: specs/rust-m0r1-source-runtime.md and specs/rust-m0r1-session-delete-tester-brief.md v1.0.2 operation contracts. Import MODULE test_mcp_list, compose TestMcpList("test_three_profiles"), register cleanup BEFORE setUp(). Choose bootstrap root/"project" WITHOUT mkdir; set empty profile/bootstrap, _configure_environment(), _install_runtime() ONCE. Persist supplied complete source-status argv and P --version results BEFORE assertions; exact exit0/stopped+LF and opencode vlocal+LF respectively, stderr empty. P/preflight are separate parent inputs. Public returnkeys process_started/exit/stdout/stderr/timed_out/reaped/signal/elapsed_seconds/completed_monotonic/completed_at_utc; preserve inherited namespaces, add serve.

Five cases, exact P supplied prefix:
1. P serve --hostname 127.0.0.1 --port 0. Env OPENCODE_PASSWORD=mcp-list-test-password. Parse server listening on URL+LF; SIGINT once for shutdown.
2. P serve --stdio --hostname 127.0.0.1 --port 0 --cors https://serve-one.invalid --cors https://serve-two.invalid. Samepassword. Parse JSON line {url:URL}; keep stdin open through checks, close for EOF shutdown.
3. Configure own service password via _service_command(["set","password","mcp-list-test-password"]). Mark service_maybe_started BEFORE P serve --service --hostname 127.0.0.1 --port 0. Parse listening line; public service status identifies SAME URL; public service stop then reap launched process.
4. Hold owned listening socket127.0.0.1:PORT. P serve --stdio --hostname 127.0.0.1 --port PORT. Bindfailure, NO alternate-port announcement.
5. P serve --service --stdio --hostname 127.0.0.1 --port 0. Logical diagnostic --service and --stdio cannot be combined.

Narrow Popen stdin/stdout/stderr orchestration allowed; no new framework. Exact exits/diagnostics/CORS oracles await coordinator capture BEFORE dependent writing/GO.

HTTP: Basic username opencode, correct password mcp-list-test-password, NEVER record authorization headers. Authenticated GET /api/info200 FLAT {version:"local",pid:POSITIVE_INT,urls:[...URL...],paths:{tmp:STRING}}; PID matches launched server. Early503 contains full health object; preserve while polling to200 within90s; malformed/unexpected failures fail. After ready missing/wrong credentials GET require401/emptybody/WWW-Authenticate: Basic realm="Secure Area". STDIO: authenticated GET and OPTIONS preflight EACH declared Origin exposes matching allow-origin; unlisted https://serve-blocked.invalid has NO allow-origin. Preflight requested method GET/header authorization. Capture settles statuses/otherheaders. GET /api/session/active => {data:{}}; NO session/model activity.

SERVE06: HTTP10s/startup90s; signal/EOF actual completion+reap10s FIRSTaction, service90s+postreturnwitness10s; fallback2s each never qualifies. Record before launch, retain ALL partial streams/knownHTTPstatus/bytes/readerrors BEFOREfailure, actual attempted actions/exit/reap/deadlines. Every owned process/listener gone and own service stopped after EACHcase. Full original JSON/provider/config/streams PRIVATE/hashbound; coordinator public projection. Five parameter residualsM0.29; no whole/native qualification. One focused stdlib unittest discover test_serve.py from C/rust/e2e; PYTHONPATH cli-mcp:cli-serve. Root executes apps/tests/audit/review; AST-only allowed to tester.

## v1.0.1 — captured public oracles; final test writing authorized

Initialcapture is NOT acceptance; same5cases. FOREGROUND SIGINT: exit130, signalNone (ordinaryreturncode), exact stdout `server listening on URL`+LF, stderrempty. STDIO EOF: exit0, exact compact JSON {"url":"URL"}+LF, stderrempty. SERVICE: launchedserve exit130/listeningline/stderrempty; publicstop CLI exit0/stdoutstderrEMPTY. Running service status exact sameURL+LF, aftereach/final exact stopped+LF.

Bothnegatives exit1/stdoutEMPTY/no readiness announcement. CONFLICT stderr contains exact line `Error: --service and --stdio cannot be combined`. OCCUPIED after ANSI removal contains exact logical message `Failed to start server. Is port PORT in use?` with heldPORT substituted. Do NOT require EADDRINUSE/Errorheading/fullstderrbytes. Full negative stderr PRIVATE/hashbound, only logical diagnostics published.

Credentialselection: foreground/stdio set ONLY synthetic OPENCODE_PASSWORD; SERVICE removes BOTH OPENCODE_PASSWORD and OPENCODE_SERVER_PASSWORD to exercise publicly configured synthetic password. AllpositiveAPIpids match launchedprocess. Missing/wrong Basic401/bodyempty/exact WWW-Authenticate Basic realm="Secure Area". Emptyactive map/configunchanged/strictownedlistenerprocesscleanup/occupiedsocketpreserved remain required.

STDIOCORS: allowed GET200/allow-origin EXACT origin; blocked GET200/NOallow-origin. ALLOPTIONS204/emptybody, allow-origin onlyallowed. Allow-methods GET, HEAD, PUT, PATCH, POST, DELETE; allow-headers authorization; max-age86400. Varytokens allowedGET {Origin,Accept-Encoding}, blockedGET {Accept-Encoding}, OPTIONSall {Access-Control-Request-Headers}. Compare headernames/tokens case-insensitively; do not impose token order. No newscenario/productionchange.

## v1.0.2 — configuration preservation scope

Unchangedconfiguration means declared OWNED bootstrap opencode.json BYTES unchanged acrossfivecases. Setting synthetic servicepassword viaPUBLICCLI is authorized fixture setup; do NOT require unchanged private service storage, inspect it or snapshot entire globalconfigdir. No password readback required; if used value stays PRIVATE. Fivecases/oracles/deadlines unchanged.

## v1.0.3 — exact fixture credentials

ALL authenticated requests use username EXACT opencode and correct password EXACT mcp-list-test-password, matching env/configured fixture. WRONG probe password EXACT wrong-owned-password; MISSING probe omits Authorization ENTIRELY. Syntheticpassword was descriptive, NOT literal string syntheticpassword. Do NOT publish Authorization headers. No case/oracle changes.

## v1.0.4 — consolidated existing SERVE06 requirements

One startup90s deadline from LAUNCH through announcement AND authenticated health200. Valid503 FULLhealth responses retry within SAME deadline; require typedfields/ownPID/URLmembership, allowadditionalfields/URLs, not lifecycle-code envelope. Persist EACHcompletepreflight immediately BEFOREanotheroperation/assert. Persist launchintent BEFOREPopen and failures; preserve top-level profiles.empty.cwd absolutebootstrap with inheritednamespaces.

HTTPfailure retains knownstatus, elapsedtime, availablebytes, readerrorclassification BEFOREpropagation, INCLUDING IncompleteRead.partial; neverlabelpartialcomplete. Signal/EOF10s fromFIRSTaction, servicewitness10s fromPUBLICstopRETURN, negativeCLI30s. Deadlinebreach fails EVENiflater expectedexitcode.

Exceptionalcleanup retains EVERY actual terminationattempt/result, partialstreams and reaped/unreapedoutcome; boundwaits/closeowneddescriptors/prove EACHpositive listenerUNREACHABLE. Cleanuperrorsremainvisible withoutpreventingothercleanupattempts. NegativeSTDOUTempty/no readiness; do NOTforbid http:// insidePRIVATEstderr; assertONLY approvedlogicaloccupiedmessage.

Fivecases/captured outcomes unchanged, no production/helper changes/additionalfaultscenario. Existingauth/CORS/exits/config/publication strict. Affectedstaticreview before firstgate.
