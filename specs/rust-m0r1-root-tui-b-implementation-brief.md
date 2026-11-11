# Implementation brief v1.1.1 — M0.03.b

Supersedes v1.0/v1.0.1 only for the declared runtime-profile correction. ROOTB01–03 remain; parent M0.03 and Rust parity stay open.

ROOTB01: pinned source/local CLI starts an absent owned managed service and renders real TUI without connection flags. ROOTB02: second launch reuses identical service; normal quit leaves it alive. ROOTB03: public stop plus external generation verification establishes termination.

## Profiles and finite cases

B00: preserve failed clean-profile r1 unchanged as observed limitation. Parent preload alone, no cwd runtime config, produced child-exit1 and no Home. This is not a passing positive case.
B01: declared configured development runtime, initially stopped service; root without arguments from Q/cwd emits Starting background server..., renders Home, normal quit0 leaves healthy service.
B02: unchanged configured profile/service; root again renders Home with same URL/PID/version, no startup/restart announcement. Quit0 leaves service healthy; public stop succeeds. B01/B02 share one profile; no reset.

## Runtime correction

Pinned packages/cli/bunfig.toml supplies @opentui/solid/preload; pinned tsconfig preserves JSX with @opentui/solid. Official development uses that configured package directory. Accepted lifecycle source fixtures project these exact public configurations and dependency resolution for daemon reexecution.

Coordinator supplies frozen unchanged bytes plus identities through ROOT_TUI_SOURCE_RUNTIME_JSON: bunfig_path,bunfig_sha256,tsconfig_path,tsconfig_sha256,node_modules_path. Tester verifies hashes, copies files unchanged to Q/cwd/bunfig.toml and tsconfig.json, links Q/cwd/node_modules to supplied existing baseline dependencies. No package copy/rewrite/install, custom loader or baseline patch. Record fixture hashes and dependency-link identity before/after. Keep owned cwd/home free of dotenv and unrelated configuration.

## Public operations

Before B01: service set hostname127.0.0.1, service set port PORT, service set password SECRET, service status. Use actual separate tokens, available nonzero loopback port, synthetic password. Setters0/empty stdout, initial status0/stopped+LF. No setters while preserving service. Status returns plain URL+LF or stopped+LF; get password returns plain SECRET+LF. Basic opencode:SECRET GET /api/info supplies versionlocal/PID/URLs/paths.tmp. Capture identity while each TUI open and after quit; compare all URL/PID/version.

Preserve previous isolated allowlist, actual HOME, disabled fetching/updates, short owned nongit dirs and120x30 pyte predicate Ask anything…/commands/fullcwd. Ctrl-X,q; startup90s, quit shutdown10s. Final stop0/empty stdout, stopped status, unavailable endpoint, external daemon generation nonrunning. Stop90s then observations10s are bounds. Confirmed zombie is nonrunning with actual state; no invented daemon exit code. Fallback cannot qualify stop. On failure attempt same-owned-environment public stop before directory deletion.

Tester owns only C/rust/e2e/tests/cli-root-tui/**. Coordinator supplies public fixtures/B00 summary, verifies failed-run cleanup before retry, executes tests and external checks. No production harness changes. Preserve A01–05; rerun affected regressions. Retain streams/frames/CLI/HTTP/discovery on failure too, secrets publicly redacted; mark missing/pending verification. Detached daemon stdout is unavailable. Preserve original failed artifacts. Exclude compiled replacement, standalone, explicit errors and sessions/prompts.

## Public operation clarification v1.1.1 — both briefs

The supplied dependency root is baseline/packages/cli/node_modules, not baseline/node_modules. Preserve package-local alias/store resolution, never copy contents. Before TUI retry coordinator runs a fresh owned configured-cwd preflight: absolute Bun --no-env-file absolute baseline CLI entry service status, with NO explicit preload argument. Require exit0, stdout stopped+LF, empty stderr, no service started, within30s; retain streams and runtime identities. Failure blocks retry.

If test source and A inputs are unchanged, focused B retry plus preserved A01–05 results from failed r2 is sufficient. Report separately five reused A passes and the new ordered B result, never claim one passing six-test run. Preserve both failed attempts, including r2 failed setup/cleanup; no observed daemon is not evidence of successful public stop. Coordinator verifies prior cleanup before retry.
