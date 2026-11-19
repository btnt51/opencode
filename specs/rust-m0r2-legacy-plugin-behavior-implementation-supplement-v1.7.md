# Legacy natural shell.env implementation supplement v1.7

1-078 / M0.54.r02, attempt9. Requirements SL01–SL06.

- **SL01.** Exact Legacy e51fc3232e41bfaa73e7d324f0d40112337b04a0, Bun1.3.14, historical-lock. Evidence-only. Previous unchanged HTTP/WebSocket timeout remains open.
- **SL02.** Reuse pinned test/server/httpapi-v2-pty.test.ts non-WebSocket harness, actual HttpApiApp.webHandler().handler and owned tmpdir/DB/disposal. Natural HTTP handler performs plugin loading and hook invocation, with no direct call to hook or Core Pty.create.
- **SL03.** Use same local plugin as prior test, SHARED=plugin, PLUGIN=plugin, TERM=plugin, HOOK_CWD=input.cwd. Caller CALLER=caller, SHARED=caller, TERM=caller. POST /api/pty, x-opencode-directory with project, /bin/sh with child cwd. Actual script checks terminal stdin/stdout and writes the five environment values as one LF-terminated pipe-delimited record. Pass owned marker path via separate shell argument.
- **SL04.** Expect HTTP200, matching location, positive child PID. Public GET reaches exited/exitCode0. Read exact bytes caller|plugin|plugin|xterm-256color|<owned child> LF. Record structured public statuses and marker.
- **SL05.** DELETE204, subsequent GET404, child PID absent, real instance cleanup and DB reset. Private namespace with owned devpts. Reuse D06 private devpts/character-device ptmx bind and ensure teardown, or document equivalent scoped readiness. No production changes.
- **SL06.** Case “observes plugin shell environment through a real PTY child marker”, 30s/180s. Freeze new fixture/runner and actual inputs. Record actual handoff, exit/reap/owned root absence and canonical/review. Scope exact natural legacy-plugin:hook:shell.env marker only. No WebSocket, plugin shell client or broad PTY qualification.

Canonical route binding for SL02–SL05. The legacy instance /pty compatibility branch hides exited sessions. Bind the separate server /api/pty handlers mounted by HttpApiApp with PluginPtyEnvironment.layer. This route naturally loads the legacy shell.env plugin and returns the retained exited PTY until removal.
