# M0.19 public tester brief v1.0.7

RELOAD01–04, one ordered unittest, THREE CLI calls. Owner only rust/e2e/tests/cli-reload/test_reload.py. Plan first, AST only; root runs applications/OS. No models, external endpoints, browsers or private endpoint/credential discovery.

Public companions:
- /home/btnt51/ai/opencode/rust/target/continuation-worktree/specs/rust-m0r1-source-runtime.md
- /home/btnt51/ai/opencode/rust/target/continuation-worktree/specs/rust-m0r1-session-delete-tester-brief.md v1.0.2, helper operations only.

Module-import test_mcp_list. Compose inner=TestMcpList("test_three_profiles"), register independent outer cleanup, inner.setUp(), profile_roots={"empty":inner.root/"project"}, bootstrap=profile_roots["empty"], _configure_environment(), _install_runtime() once. Do not precreate bootstrap. Read ROOT_* inputs from parent os.environ. Preserve inherited namespaces; add reload. CLI cwd=inner.bootstrap; reuse installed runtime.

Immediately snapshot actual bootstrap/opencode.json ORIGINAL bytes privately, then write:
{"agents":{"reload_probe":{"mode":"primary","description":"RELOAD_OLD"}}}
Before any startup set inner.environment["OPENCODE_FILEWATCHER_DISABLE"]="1". Complete source-status argv verbatim returns stopped\n; P --version returns opencode vlocal\n; both exit0/empty stderr. Save each immediately. Public service setters/start per companion; service_maybe_started=True beforehand. HTTP Basic opencode:mcp-list-test-password. Explicit CLI _run uses extra_env={"OPENCODE_PASSWORD":"mcp-list-test-password"}; standalone uses clean inner.environment.

Health: flat version local, positive integer pid, urls includes U, paths.tmp string; extras allowed. Readiness90s, request≤10s/remaining; retry only complete typed-health503. Activate GET /api/integration with URL-encoded location[directory]=absolute bootstrap:200 envelope location.directory equals bootstrap, data array. At most5attempts,10s/request,200ms between; retry only complete503 JSON-object code service_starting/service_stopping. GET /api/plugin same query: opencode.config.agent active, no failed entry. GET /api/agent same query: envelope location/data array contains reload_probe, mode primary, expected description.

POST /api/session JSON {"title":"RELOAD_KEEP","location":{"directory":"BOOTSTRAP"}}, substituting actual path:200 {data:SessionInfo}; retain ID. GET /api/experimental/session/ID/export →{data:{info,messages:[]}}; retain full canonical export.

RELOAD01: deliberately change only description to RELOAD_NEW; retain actual NEW bytes; public agent read must still show OLD before P reload --server U. Natural exit0, exact stdout Configuration reloaded\n, empty stderr. Repeat integration/plugin activation, then require NEW. No second edit/restart or speculative retries.
RELOAD02: P reload --standalone, same cwd; natural0, identical stdout, empty stderr.
RELOAD03: P reload --server REFUSED_URL; owned bound non-listening socket held throughout. Natural1, empty stdout; ANSI-stripped first logical stderr line Error: Could not reach server at REFUSED_URL (actual URL); permit additional private diagnostics.

After each: agent NEW, same managed PID/version/URLs, identical canonical export, GET /api/session?parentID=null&order=desc&limit=20 data contains exactly sentinel ID (permit/retain pagination metadata), GET /api/session/active {data:{}}, config equals intentional NEW bytes. Retain separate ORIGINAL/OLD/NEW/after byte snapshots.

RELOAD04: CLI30s; service90s/frozen stopped witness10s. _run returns process_started,exit,stdout,stderr,timed_out,reaped,signal,elapsed_seconds,completed_monotonic,completed_at_utc. Standalone narrow stdlib Popen: supplied argv, bootstrap cwd, clean inner.environment, DEVNULL stdin/PIPE outputs; publish PID/argv/cwd immediately, register cleanup before communicate30s; retain partial streams before bounded2s fallback waits, sticky timeout/actions. Require actual start/reap, no harness timeout/signal/fallback for expected outcomes. Root observes child metadata only.

Save each operation before next/assert, including live health/PID, to ROOT_TUI_ARTIFACT_DIR/reload-public-evidence.json (original PRIVATE), preserving profiles.empty.cwd. HTTP status/partial bytes/read errors/timing retained. Independently attempt exact ORIGINAL restoration/readback before inner.doCleanups; restoration failure fails cleanup but cannot skip helper cleanup. Do not change helper expectations/bookkeeping. Preserve original failure/all cleanup outcomes; frozen helper unchanged. All streams/config/session/system originals private/hash-bound; root sanitizes. Root focused unittest from rust/e2e with approved PYTHONPATH, required checks/review.

## Public health/service operation v1.0.5

Authenticated GET U/api/info initially and after each CLI case. HTTP Basic opencode:mcp-list-test-password. Both200 and retryable503 require SAME complete flat {version:"local",pid:positive integer,urls:string-array including owned U,paths:{tmp:string},...}; extras allowed. Initial readiness one90s deadline, request≤10s/remaining. First valid200 establishes ready; retry onlyvalidtyped503. Unexpected status/transport/read error/malformed body fails with retained evidence. _service_status is separate CLI observation, never HTTP readiness replacement. Public service setters exit0/empty stdout/stderr; start and running status exit0/exact U+LF stdout/empty stderr, with U=http://127.0.0.1:RESERVED_PORT. Retain actual start/reap/bounds before assertions. No scenario changes.

## Public operation repair v1.0.6

Configure the COMPOSED INNER helper explicitly: inner.profile_roots={"empty":inner.root/"project"}; inner.bootstrap=inner.profile_roots["empty"]; then inner._configure_environment(); inner._install_runtime(). ORIGINAL file must exist/read as actual bytes; no None fallback. Persist the DECLARED reload-public-evidence.json path, preserving inherited namespaces/profiles.empty.cwd. JSON-safe byte encoding retains actual full/partial HTTP bytes, IncompleteRead.partial, known status, timing and errors. Public plugins use id/state.status: opencode.config.agent active, ALL entries nonfailed; agent mode primary. Inventory exactly sentinel ID, never filter unexpected IDs away. Hold port reservation through setters; release beforestart. EVERY preflight/service/CLI process validates start/reap/expectedexit/bounds/no timeout/signal/fallback. Register standalone cleanup immediately after launch BEFORE any save/wait, retain actual final lifecycle/partial/fallback facts. Persist actual ORIGINAL restore/readback and frozenhelper cleanup outcome. No new cases/framework. First independent run remains setupERROR0.014s BEFORE ANY CLI; not an application result.

## Existing partial-stream requirement v1.0.7

RELOAD04: at EVERY existing TimeoutExpired stage (initial communication, fallback, cleanup/reap), retain all available stdout/stderr privately BEFORE another wait, signal, raise or outcome record. Keep successive snapshots with stage/timing and actual final lifecycle facts; never erase earlier evidence. No new cases/fault injection/framework/deadline. R2 normal-path PASS remains observed but not accepted pending this correction, full required rerun and affected review.
