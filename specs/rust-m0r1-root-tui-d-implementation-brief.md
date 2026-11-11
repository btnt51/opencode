# IMPLEMENTATION BRIEF v1.0.0 — M0.03.d

## Requirements / finite catalog

- **ROOTD01:** pinned source-development root TUI with `--standalone`, managed status initially stopped, renders real Home; normal quit ends private server; status remains stopped.
- **ROOTD02:** same standalone invocation alongside owned source/local managed sentinel renders Home, uses distinct private server, normal quit removes private generation and preserves sentinel URL/PID/version/health. Finally public-stop sentinel.
- **ROOTD03:** retain observations; publish actual TUI PID immediately after spawn, Home timestamp, quit-request timestamp before sending keys, client-exit timestamp/code/signal. Coordinator continuously witnesses live owned private descendants during Home and original generations nonrunning within10s after quit; sentinel termination within10s after public-stop result. No invented private endpoint/exit code.

Two ordered phases in one owned profile; no further cases. Existing A05 already covers --server/--standalone conflict.

## Runtime/preflight

Reuse accepted child-b source-dev runtime: pinned CLI bunfig/tsconfig in owned cwd; dependencies **B/packages/cli/node_modules**; clean environment with actual HOME preserved, owned application-home/XDG/config/temp, updates/model fetching disabled. No dotenv/unrelated runtime configs.

Before any server:

```
Bun --no-env-file ABS_BASELINE_ENTRY service status → stopped\n
SOURCE_PREFIX --version → opencode vlocal\n
```

Exit0/empty stderr. First command has no explicit preload; cwd configuration must suffice.

Baseline immutable `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Standalone launches same executable/entry `serve --stdio --port 0`, private credential, child lifetime through scope/stdin lease; no managed registration/version replacement. Private URL/password need not appear in output. Witness generation termination; daemon exit code need not be available.

Between phases public service setters: hostname127.0.0.1, available nonzero port, synthetic password; then start. Setters0/empty stdout; start/status plain URL+LF; get-password secret+LF privately/redacted publicly. Basic opencode:SECRET GET /api/info gives sentinel version local and stable PID/URL before/after D02. Stop0/empty stdout; status stopped; endpoint unavailable; generation nonrunning.

## Ownership/checks

No production edits. Tester owns only C/rust/e2e/tests/cli-root-tui/**, reusing existing helpers. Coordinator owns execution/evidence/continuous OS witness, starts observer before launch. Missing external witness prevents acceptance.

Real120×30 PTY; one frame contains Ask anything…, commands and full short cwd. Quit Ctrl-X then q. Startup90s, normal quit10s, public stop90s, subsequent observation10s. Fallback cleanup cannot establish success; preserve failures/prior tests. Full required unittest corpus, canonical Bun check, AST/diff check and final read-only review before acceptance. No models/new framework/compiled profiles/sessions/prompts/broader M0.03 closure.
