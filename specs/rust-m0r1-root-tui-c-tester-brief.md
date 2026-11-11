# Public tester brief v1.0.2 — M0.03.c

Return plan first. Public CLI/HTTP/PTY only; read owned tests and supplied public runtime/artifact inputs, no production source/introspection/DB. Own only C/rust/e2e/tests/cli-root-tui/**; preserve existing cases and others' edits. Coordinator executes apps/tests/builds/Git and external generation witness.

ROOTC01 explicit version warning/preservation; ROOTC02 managed replacement; ROOTC03 evidence/cleanup.

Inputs: existing source ROOT_TUI_COMMAND_JSON and ROOT_TUI_SOURCE_RUNTIME_JSON/configured child-b fixture, ROOT_TUI_ARTIFACT_DIR; new ROOT_TUI_DEV_A (version9.8.7/dev), ROOT_TUI_DEV_B (9.8.8/dev), ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON (opaque complete source-status argv without explicit preload). Coordinator verifies genuine artifacts; do not build/modify/relocate them.

Linux arm64/glibc, supplied existing baseline dependencies accessible. Reuse child-b short owned cwd/home/config/XDG/temp and exact runtime files/link to baseline/packages/cli/node_modules. Preserve actual HOME/approved PATH; clean allowlist, disabled updates/model fetching, synthetic password, no provider keys or installed-service operations. No library override/custom loader/install/asset patches. Passing preflight is not compiled-TUI proof.

## Preflight before setup

Source opaque preflight: stopped+LF. DEV_A --version:opencode v9.8.7+LF; DEV_B --version:opencode v9.8.8+LF. DEV_A/B service status:stopped+LF. All exit0 without errors, source has no explicit preload. Retain streams/results.

## One ordered profile

Using DEV_A: service set hostname 127.0.0.1; service set port PORT; service set password SECRET; service start. Available nonzero loopback PORT; setters0/empty stdout; start0/plain URL+LF. Status returns URL or stopped+LF; get password returns SECRET+LF, not JSON; raw secret private/publicly redacted.

Basic opencode:SECRET GET URL/api/info returns JSON identity; retain status/body.

C01: launch source prefix --server URL. Real Home/composer and owned cwd; stderr contains exactly the logical warning:
Warning: Server at URL has version 9.8.7; this client is local. Continuing anyway.
Substitute actual URL. Normal quit0/no signal, old URL/PID/version9.8.7 unchanged while open/after quit.

C02: DEV_B root with no arguments, same state. Real Home/composer; version9.8.8/newPID replaces old generation, configured URL unchanged. Capture identity while open/after normal quit0/no signal; new service remains healthy. C02 may show replacement progress; do not require C01 warning there.

Actual120x30 VT predicate: Ask anything… +commands+fullshortcwd in same decoded frame. Ignore random example; incremental UTF8/pyte/query replies. Quit Ctrl-X thenq.

Finally DEV_B service stop0/empty stdout; subsequent status stopped+LF, endpoint unavailable and owned generation nonrunning. Coordinator continuous witness covers old/new identities and termination; publish PID observations promptly. Do not invent detached daemon exit codes. Startup90s, client quit10, public stop90, post-result observation10. Cleanup fallback cannot qualify acceptance.

Retain streams, rendered frames, commands/cwd/redacted env, HTTP/CLI outcomes and failures. Mark unavailable observations and coordinator verification pending; only final external audit accepts. On failure cleanup public stop before deleting owned state. No real model calls. Parent M0.03 and Rust parity open; no standalone/session/prompt/new framework.

Public clarification v1.0.2: compiled version stdout is exactly "opencode v9.8.7\n" / "opencode v9.8.8\n", exit0/empty stderr. API info versions remain bare9.8.7/9.8.8. Preserve the initial partial preflight as an expectation-format error; no artifact/case scope changed.
