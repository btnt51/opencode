# Public tester brief v1.1.1 — M0.03.b

Supersedes v1.0/v1.0.1 for the runtime-profile correction. Return updated plan before editing. ROOTB01 absent-service startup; ROOTB02 compatible reuse/persistence; ROOTB03 public stop and coordinator generation verification.

## Profiles

B00: supplied sanitized fixtures/rust-m0r1-root-tui-b/clean-runtime-failure.json retains original failed clean-cwd run: no Home, child-exit1. Preserve failed classification; do not treat it as configured positive evidence or inspect private traceback.
B01: declared development runtime, absent owned service; root CLI without connection flags opens real Home, normal quit0 leaves service healthy.
B02: unchanged profile/service, second root launch reuses same URL/PID/version; normal quit0 leaves healthy service, then public stop succeeds. Ordered phases, no reset. Original clean-directory portability is not claimed.

## Public runtime inputs

Existing ROOT_TUI_COMMAND_JSON and ROOT_TUI_ARTIFACT_DIR plus ROOT_TUI_SOURCE_RUNTIME_JSON with bunfig_path,bunfig_sha256,tsconfig_path,tsconfig_sha256,node_modules_path. Config files are frozen public runtime inputs: verify hashes; copy bytes unchanged into Q/cwd/bunfig.toml and tsconfig.json; link Q/cwd/node_modules to supplied existing dependency root preserving resolution. Record copied-file hashes/link identity before/after. No installation, package rewriting, custom loader, production-source reading or baseline modifications. Owned cwd/home remain free of dotenv and unrelated config.

Retain previous explicit environment allowlist: actual HOME and approved PATH, C.UTF-8 locale, TZ=UTC, TERM=xterm-256color; owned TMPDIR/test-home/config/four XDG roots; OPENCODE_DISABLE_AUTOUPDATE=1, OPENCODE_DISABLE_MODELS_FETCH=1, synthetic OPENCODE_PASSWORD; GIT_CONFIG_NOSYSTEM=1,GIT_CONFIG_GLOBAL=/dev/null. All other variables absent. Short nonsymlink nongit Q, cwdpath<35characters; no real credentials/models/installed-service discovery.

## Operations

Before B01 run PREFIX service set hostname 127.0.0.1; service set port PORT; service set password SECRET; service status. Available nonzero loopback PORT. Setters0/empty stdout, initial status0/stopped+LF. No setters while service runs.

B01 must emit Starting background server...; B02 must not announce startup/restart. Each real120x30 PTY shows same-frame Ask anything… +commands+fullQ/cwd, ignoring random example. Incremental UTF8/pyte and terminal-query replies. Ctrl-X then q; startup90s, shutdown10s from quit; require0/no signal/fallback.

Service status returns plain URL+LF or stopped+LF; service get password returns plain SECRET+LF, neither JSON. Assert password match, redact publicly. Authenticated GET URL/api/info Basic opencode/SECRET returns versionlocal,pid,urls,paths.tmp. Record status/body while each TUI open and after each quit; compare identity.

Final service stop0/empty stdout; status stopped, endpoint unavailable, external owned generation nonrunning. Stop90s then observation10s. Root handles generation checks; tests leave external verification pending/final acceptancefalse. Confirmed zombie may be recorded nonrunning, no invented exit code. Fallback never qualifies public stop. Failure cleanup attempts same-owned public stop before deleting directories.

Persist streams/outcomes/frames/discovery/HTTP, including failures; explicitly mark missing/timeouts/fallback. Secret stdout/private diagnostics stay private. Detached daemon stdout unavailable: do not invent it. Write only C/rust/e2e/tests/cli-root-tui/**, may reuse those test helpers, no production/DB inspection. Coordinator executes tests and verifies prior cleanup before retry. Preserve A01–05, rerun affected regressions. No new framework or broader parent/Rust acceptance.

## Public operation clarification v1.1.1 — both briefs

The supplied dependency root is baseline/packages/cli/node_modules, not baseline/node_modules. Preserve package-local alias/store resolution, never copy contents. Before TUI retry coordinator runs a fresh owned configured-cwd preflight: absolute Bun --no-env-file absolute baseline CLI entry service status, with NO explicit preload argument. Require exit0, stdout stopped+LF, empty stderr, no service started, within30s; retain streams and runtime identities. Failure blocks retry.

If test source and A inputs are unchanged, focused B retry plus preserved A01–05 results from failed r2 is sufficient. Report separately five reused A passes and the new ordered B result, never claim one passing six-test run. Preserve both failed attempts, including r2 failed setup/cleanup; no observed daemon is not evidence of successful public stop. Coordinator verifies prior cleanup before retry.
