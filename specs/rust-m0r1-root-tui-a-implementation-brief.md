# Implementation brief v1.0.2 — M0.03.a

Analyst contract. No production writes; tester owns rust/e2e/tests/cli-root-tui/**. Coordinator owns briefs/evidence/acceptance/plan updates. No implementer or new capture framework required. Baseline and accepted artifacts remain unchanged.

ROOTA01: execute unchanged pinned CLI/TUI, not Rust/backend or corrected worktree TUI. Baseline R/rust/target/v2-baseline commit3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
ROOTA02: real Home/composer renders selected directory via explicit server.
ROOTA03: nonexistent directory and conflicting connection flags reject before connection.
ROOTA04: retain terminal/stdout/stderr/exit/public endpoint observations and clean owned processes/state.

Let P be supplied opaque CLI command array prefix; Q owned parent with cwd/project children; U owned genuine pinned server. Clients cwd Q/cwd.
- A01: --server U → Home/composer Q/cwd; normal quit0.
- A02: --server U Q/project → Home/composer Q/project; normal quit0.
- A03: --server U ../project → same selected directory as A02; normal quit0.
- A04: --server TRAP Q/missing → exit1, ENOENT/directory-not-found diagnostic; no TUI or trap requests.
- A05: --server TRAP --standalone → exit1, diagnostic '--server and --standalone cannot be combined'; no TUI/trap requests.

Root handler changes cwd before connection. Explicit server checks authenticated /api/info then retained TUI initialization. Start genuine server with P+['serve','--stdio','--hostname','127.0.0.1','--port','0']; keep stdin open, parse stdout JSON {url}. Set same synthetic OPENCODE_PASSWORD on server/client. GET /api/info Basic opencode/password returns version,pid,urls,paths.tmp; PID unchanged before/after TUI.

Fresh owned XDG/config/data/state/cache/test-home; preserve actual HOME. Set DISABLE_AUTOUPDATE and DISABLE_MODELS_FETCH via OPENCODE_ prefix; remove provider credentials, telemetry exporters, askpass and inherited route/story overrides. No project plugins/model requests. Root supplies resolved Bun/preload command.

Actual PTY, separate stderr, TERM=xterm-256color, >=80x24; pyte VT with incremental UTF8 and terminal-query replies. Quit Ctrl-X then q; require0/no signal, await server after closing stdin. Fallback cleanup never counts as normal exit. Startup90s/shutdown10s are test limits.

Run exact five cases, scoped static checks and independent review. Parent M0.03 stays open for managed missing/reuse/version replacement, standalone lifecycle, explicit failures/version mismatch, session/continue/prompt/reopen and remaining root options. Preserve original pinned prompt race.

## Public clarification v1.0.1 (both briefs)

Use120x30 PTY. A01–03 must show in SAME decoded VT frame: composer prefix `Ask anything…`, footer `commands`, full expected absolute Q/cwd or Q/project. Random quoted example is not asserted. Use short absolute nonsymlink Q, full selected path<35characters, Q/home outside selected dirs, no Git repo; thus no ~ substitution, branch suffix or path truncation. Retain that rendered frame.

Build new application env, never inherit whole env. Preserve actual HOME and coordinator-approved PATH only, then set LANG=C.UTF-8,LC_ALL=C.UTF-8,TZ=UTC,TERM=xterm-256color,TMPDIR=Q/tmp,OPENCODE_TEST_HOME=Q/home,XDG_CONFIG_HOME=Q/xdg/config,XDG_DATA_HOME=Q/xdg/data,XDG_STATE_HOME=Q/xdg/state,XDG_CACHE_HOME=Q/xdg/cache,OPENCODE_CONFIG_DIR=Q/config,OPENCODE_DISABLE_AUTOUPDATE=1,OPENCODE_DISABLE_MODELS_FETCH=1,OPENCODE_PASSWORD=<fresh synthetic>,GIT_CONFIG_NOSYSTEM=1,GIT_CONFIG_GLOBAL=/dev/null. Create directories first; same case env/password server+clients. All other variables absent, including provider/legacy passwords, telemetry/askpass/browser/display/socket/config overrides/route/story/fastboot/Node/Bun options. No real credentials/model requests. Prefix opaque; absolute preload supplied by coordinator, never inspect it.

## ROOTA04 correction v1.0.2

Five cases/ownership/environment unchanged. Persist every case before cleanup even assertion/startup failure: actual command/cwd and sanitized env description; raw PTY/stdout, separate stderr, exit/signal, timeout/fallback flags; success or failure VT frame. A01–03 retain server stdout/stderr/exit/signal and authenticated /api/info HTTP status/body before and after TUI. A04–05 retain trap identity/request list+count and client streams/status. Mark missing observations explicitly; never reconstruct them later. Raw private diagnostics remain separate from concise public results.

After normal client exit close server stdin; pinned stdio server must naturally exit0/no signal within10s. Timeout/fallback termination fails normal-shutdown acceptance even when cleanup succeeds. Fallback only prevents leaks. Root preserves initial diagnostic run and reruns all five with corrected persistence. No new framework or production change.

Normal shutdown10s starts when quit is sent/client or stdin is closed/server; it is not measured after exhausting the90s startup limit. Retain elapsed/timeout outcomes.
