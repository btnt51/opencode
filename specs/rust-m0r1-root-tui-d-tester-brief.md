# TESTER BRIEF v1.0.0 — M0.03.d

Return plan first. Public CLI/HTTP/PTY only. Do not inspect production source, process internals or databases. Coordinator supplies external generation observations.

**ROOTD01:** standalone without managed service. **ROOTD02:** standalone alongside owned managed sentinel. **ROOTD03:** timely evidence and cleanup.

## Inputs/runtime

Use supplied source command, artifact directory and accepted source-dev fixture: unchanged supplied bunfig/tsconfig in owned cwd, dependency alias rooted at B/packages/cli/node_modules. Actual HOME preserved; owned application-home/XDG/config/temp; established clean environment; updates/model fetching disabled. No provider credentials/dotenv/unrelated configuration.

Preflight before servers:

```
Bun --no-env-file ABS_BASELINE_ENTRY service status → stopped\n
SOURCE_PREFIX --version → opencode vlocal\n
```

Both exit0/empty stderr. First intentionally lacks explicit preload; failure blocks phases.

## Two ordered phases

D01: initial public status stopped; SOURCE_PREFIX --standalone from Q/cwd. Actual Home; quit normally; client exit0/no signal; service status still stopped. Coordinator must witness live owned private generation during Home and its termination after quit.

D02: configure/start owned managed sentinel, then same standalone invocation. Actual Home/normal exit0/no signal. Coordinator verifies distinct private generation and its termination. Sentinel remains unchanged/healthy.

Use120×30 PTY/existing VT interpretation. One frame includes Ask anything…, commands, full short Q/cwd. Quit Ctrl-X then q.

Persist immediately on occurrence, not just test completion: phase ID + actual TUI subprocess PID after spawn; Home timestamp; timestamp before sending quit; client exit timestamp/code/signal. Retain failures/missing observations. Coordinator follows owned descendants; tests do not inspect them. No private endpoint discovery/fabricated server exit required.

## Sentinel

Between phases public service setters hostname127.0.0.1, available nonzero port, synthetic password, then service start. Setters exit0/empty stdout; start URL+LF. service status URL/stopped+LF; service get password secret+LF privately/redacted publicly.

Basic opencode:SECRET GET URL/api/info: version local, stable PID/URL before and after D02. Finally service stop0/empty stdout; status stopped; endpoint unavailable; coordinator confirms sentinel nonrunning.

Bounds: startup90s, quit10s, stop90s, post-result observation10s. Fallback termination cleans leaks but cannot satisfy acceptance.

Write only C/rust/e2e/tests/cli-root-tui/**. Preserve prior cases/failure evidence. Coordinator executes full unittest corpus and required checks; tests leave external witness pending/final acceptance false. Parent M0.03 remains open.
