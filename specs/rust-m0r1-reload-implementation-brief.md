# M0.19 implementation brief v1.0.7

RELOAD01–RELOAD04: finite pinned-source reload reference. No production/helper changes.

Technical context: pinned reload handler, ServerConnection, Protocol location group, Server location handler. CLI selects server, invokes no-body POST /api/location/reload and prints Configuration reloaded plus LF after success. Location rebuild and plugin activation are distinct barriers; GET integration waits for activation. Never forward internal findings to tester.

RELOAD01: owned managed server, project agent reload_probe/primary with description RELOAD_OLD. Disable filesystem watcher before all startups. Activate/read OLD, deliberately rewrite only description to RELOAD_NEW, read OLD again before command. P reload --server U must naturally exit0, exact stdout Configuration reloaded\n, empty stderr. Repeat public integration/plugin activation then require NEW. Preserve managed identity and genuine empty titled sentinel session/export.
RELOAD02: P reload --standalone from installed bootstrap; natural0, identical stdout, empty stderr. Separate owned CLI/child generation and cleanup root-witnessed without endpoint/credential discovery. Managed agent/session/config/identity preserved.
RELOAD03: P reload --server REFUSED_URL, owned bound non-listening socket held throughout. Natural1, empty stdout; ANSI-stripped first logical line Error: Could not reach server at REFUSED_URL. Remaining trace private. No fallback/state mutation.
RELOAD04: evidence, bounds, real byte snapshots, independent cleanup, private originals.

Fixture JSON {"agents":{"reload_probe":{"mode":"primary","description":"RELOAD_OLD"}}}. Set OPENCODE_FILEWATCHER_DISABLE=1 before managed/standalone startup. Explicit CLI extra_env OPENCODE_PASSWORD=mcp-list-test-password; standalone clean inner.environment. HTTP independently Basic opencode:mcp-list-test-password.

Before replacing fixture, retain actual installed ORIGINAL bootstrap/opencode.json. Distinct ORIGINAL/OLD/NEW/after snapshots; after each call require intentional NEW bytes, same canonical sentinel export, paginated inventory exactly sentinel ID, empty active map, same health PID/version/URLs and agent NEW. Cleanup restores exact ORIGINAL before frozen helper cleanup; independent failures recorded and cannot skip remaining cleanup. Do not alter helper expectations/bookkeeping.

Public activation and session API shapes are in paired tester brief. Three CLI calls, one ordered unittest. CLI30s, HTTP10s/remaining readiness90s, service90s, frozen stopped witness10s. Every operation saved before next/assert, live PID/health retained. Actual start/reap, no harness timeout/signal/fallback for expected outcomes. Standalone Popen has bounded2s fallback waits and sticky partial/failure facts.

Root capture v103-r2 passed all three gates/preservation and ORIGINAL restore; v101-r1 remains failed (pre-activation catalog and missing fixture restore). Captures do not replace independent acceptance. Ownership: tester only rust/e2e/tests/cli-reload/test_reload.py; root runtime/OS/docs/matrix/Git; final read-only reviewer. Fresh tester plan first, AST only. Root focused unittest, canonical check, cleanup audit/review. Evidence originals including config/session/system/diagnostic values private/hash-bound; root recursive projections. No models/external endpoints.

Reuse accepted:cli:help-reload. Preserve969 IDs, expected805accepted/164missing, both local parameter residuals M0.29; no whole-command/native/platform acceptance.

## Public health/service operation v1.0.5

Authenticated GET U/api/info initially and after each CLI case. HTTP Basic opencode:mcp-list-test-password. Both200 and retryable503 require SAME complete flat {version:"local",pid:positive integer,urls:string-array including owned U,paths:{tmp:string},...}; extras allowed. Initial readiness one90s deadline, request≤10s/remaining. First valid200 establishes ready; retry onlyvalidtyped503. Unexpected status/transport/read error/malformed body fails with retained evidence. _service_status is separate CLI observation, never HTTP readiness replacement. Public service setters exit0/empty stdout/stderr; start and running status exit0/exact U+LF stdout/empty stderr, with U=http://127.0.0.1:RESERVED_PORT. Retain actual start/reap/bounds before assertions. No scenario changes.

## Public operation repair v1.0.6

Configure the COMPOSED INNER helper explicitly: inner.profile_roots={"empty":inner.root/"project"}; inner.bootstrap=inner.profile_roots["empty"]; then inner._configure_environment(); inner._install_runtime(). ORIGINAL file must exist/read as actual bytes; no None fallback. Persist the DECLARED reload-public-evidence.json path, preserving inherited namespaces/profiles.empty.cwd. JSON-safe byte encoding retains actual full/partial HTTP bytes, IncompleteRead.partial, known status, timing and errors. Public plugins use id/state.status: opencode.config.agent active, ALL entries nonfailed; agent mode primary. Inventory exactly sentinel ID, never filter unexpected IDs away. Hold port reservation through setters; release beforestart. EVERY preflight/service/CLI process validates start/reap/expectedexit/bounds/no timeout/signal/fallback. Register standalone cleanup immediately after launch BEFORE any save/wait, retain actual final lifecycle/partial/fallback facts. Persist actual ORIGINAL restore/readback and frozenhelper cleanup outcome. No new cases/framework. First independent run remains setupERROR0.014s BEFORE ANY CLI; not an application result.

## Existing partial-stream requirement v1.0.7

RELOAD04: at EVERY existing TimeoutExpired stage (initial communication, fallback, cleanup/reap), retain all available stdout/stderr privately BEFORE another wait, signal, raise or outcome record. Keep successive snapshots with stage/timing and actual final lifecycle facts; never erase earlier evidence. No new cases/fault injection/framework/deadline. R2 normal-path PASS remains observed but not accepted pending this correction, full required rerun and affected review.
