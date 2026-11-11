# Implementation brief v1.0.2 — M0.03.c

ROOTC01: source/local TUI explicitly connects to a different-version genuine server, warns and preserves it.
ROOTC02: compiled dev TUI implicitly replaces an older same-channel managed server and renders real Home.
ROOTC03: retain version/identity transitions, normal client exits and successful owned-service cleanup.

Use immutable baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and child-b configured source runtime. Genuine lifecycle artifacts a/opencode9.8.7/dev and b/opencode9.8.8/dev remain at original paths under R/rust/target/qualification/m0r1-lifecycle-artifacts-r1. Root verifies manifest/report/qualification chain and binary hashes. Public identities: specs/fixtures/rust-m0r1-root-tui-c/artifacts.json.

## Preflight

Before services in an owned configured cwd, source Bun --no-env-file ENTRY service status without explicit preload must return stopped+LF/exit0. A/B --version return opencode v9.8.7 / opencode v9.8.8 plus LF; A/B service status return stopped+LF/exit0. No errors; preserve outcomes. Root supplies opaque ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON for source preflight, plus ROOT_TUI_DEV_A/B executable paths.

## Ordered cases

Setup with A: service set hostname127.0.0.1, port PORT, password SECRET (separate argv tokens); setters0/empty stdout. Available nonzero port, synthetic password. A service start0 returns URL+LF. Auth /api/info establishes old PID/version9.8.7.

C01: source command --server URL; actual Home/composer for cwd; exact stderr warning `Warning: Server at URL has version 9.8.7; this client is local. Continuing anyway.` Normal quit0/no signal. Old URL/PID/version remain healthy during/after client.
C02: B executable root, no connection flags, unchanged profile. Actual Home; old generation ends, managed identity becomes9.8.8/newPID, configured URL/password unchanged. Normal quit0 keeps new service healthy. B public stop0/empty stdout; status stopped, endpoint unavailable, new generation nonrunning.

Source explicit connection warns/continues. Initial managed selection requires exact version match. Same dev channel shares service namespace; no fabricated registration/health. Do not claim source/local implicit cross-version runtime coverage. Replacement may show startup UI; do not require explicit warning in C02.

## Runtime and ownership

Linux arm64/glibc. Keep executable paths, verified dependencies accessible. Build inputs include Solid transform/OpenTUI native/parser/PTY assets, but do not establish successful compiled TUI: C02 must prove it. No binary relocation/modification, library overrides, custom preload/stubs, install or asset extraction patches.

Use exact child-b Bun/TS files, dependency root baseline/packages/cli/node_modules, owned writable temp/cache/state/config/test-home and approved clean env; preserve actual HOME, disable updates/models, no real credentials/installed service. Compiled binaries disable autoload Bun/dotenv config; source fixture remains necessary for source invocation.

Tester owns only C/rust/e2e/tests/cli-root-tui/**, preserves earlier cases and reuses test helpers. Root owns docs/runtime/evidence/external witness.120x30 same-frame Ask anything…/commands/fullshortcwd, Ctrl-X thenq. Startup90s, quit10, stop90, post-result generation observation10. Continuous witness starts before service creation and covers old replacement plus final stop. Publish public identities promptly; preserve failures/streams/frames/HTTP/CLI and secret redaction. No invented detached exit codes; fallback cleanup cannot qualify. Parent M0.03/Rust parity remain open. No standalone/sessions/prompts/new framework.

Public clarification v1.0.2: compiled version stdout is exactly "opencode v9.8.7\n" / "opencode v9.8.8\n", exit0/empty stderr. API info versions remain bare9.8.7/9.8.8. Preserve the initial partial preflight as an expectation-format error; no artifact/case scope changed.
