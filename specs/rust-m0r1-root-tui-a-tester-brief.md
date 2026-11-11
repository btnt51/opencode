# Public tester brief v1.0.2 — M0.03.a

Return test plan before writing. Test public CLI/HTTP/terminal only; no production source/search/introspection/DB inspection. Write only rust/e2e/tests/cli-root-tui/**. Others work here; preserve their files. Coordinator alone runs tests/apps/builds/Git. No paid calls or broader M0.03 acceptance.

ROOTA01 pinned application; ROOTA02 real Home/composer and selected directory; ROOTA03 early errors; ROOTA04 observations/cleanup.

Coordinator supplies ROOT_TUI_COMMAND_JSON (opaque JSON argument array: absolute Bun, --no-env-file, resolved preload options, absolute pinned CLI entry), ROOT_TUI_ARTIFACT_DIR (owned observation directory), Python/pyte dependency. Append argv using subprocess arrays; root verifies pinned identity.

For each success start same CLI prefix with serve --stdio --hostname 127.0.0.1 --port 0. Set fresh synthetic OPENCODE_PASSWORD, keep stdin open; stdout JSON {url} identifies ready server. Basic username opencode/password authenticates GET /api/info, returning {version,pid,urls,paths:{tmp}}. Record PID before/after client and require unchanged.

Owned Q/cwd and Q/project, Q/missing absent. Client cwd Q/cwd:
- A01: --server U → real Home/composer and Q/cwd.
- A02: --server U Q/project → real Home/composer and Q/project.
- A03: --server U ../project → same selected directory as A02.
- A04: --server TRAP Q/missing → exit1, ENOENT/directory-not-found diagnostic, no TUI, zero trap requests.
- A05: --server TRAP --standalone → exit1, diagnostic '--server and --standalone cannot be combined', no TUI, zero trap requests.
TRAP is test-owned counting loopback HTTP endpoint.

PTY stdin/stdout, separate stderr, TERM=xterm-256color, >=80x24. Python pyte required. Answer capability/color/cursor queries as needed; incremental UTF8 through VT state. Raw substring matching alone cannot prove rendered directory/composer. After success send Ctrl-X then q; require exit0, no signal/fatal diagnostic. Close server stdin and await shutdown. Bounded fallback termination cleans owned processes but is not successful normal exit. Startup90s/shutdown10s are limits, not performance guarantees.

Fresh owned XDG/config/data/state/cache/test-home; preserve real HOME. Clean approved environment, updates/model fetching disabled, no credentials/providers/project plugins or inherited route/story overrides. Retain raw streams privately and concise public results.

From /home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e coordinator runs:
python3 -B -m unittest discover -s tests/cli-root-tui -p 'test_*.py' -v
No Rust TUI substitution. Parent M0.03 remains open beyond these5cases.

## Public clarification v1.0.1 (both briefs)

Use120x30 PTY. A01–03 must show in SAME decoded VT frame: composer prefix `Ask anything…`, footer `commands`, full expected absolute Q/cwd or Q/project. Random quoted example is not asserted. Use short absolute nonsymlink Q, full selected path<35characters, Q/home outside selected dirs, no Git repo; thus no ~ substitution, branch suffix or path truncation. Retain that rendered frame.

Build new application env, never inherit whole env. Preserve actual HOME and coordinator-approved PATH only, then set LANG=C.UTF-8,LC_ALL=C.UTF-8,TZ=UTC,TERM=xterm-256color,TMPDIR=Q/tmp,OPENCODE_TEST_HOME=Q/home,XDG_CONFIG_HOME=Q/xdg/config,XDG_DATA_HOME=Q/xdg/data,XDG_STATE_HOME=Q/xdg/state,XDG_CACHE_HOME=Q/xdg/cache,OPENCODE_CONFIG_DIR=Q/config,OPENCODE_DISABLE_AUTOUPDATE=1,OPENCODE_DISABLE_MODELS_FETCH=1,OPENCODE_PASSWORD=<fresh synthetic>,GIT_CONFIG_NOSYSTEM=1,GIT_CONFIG_GLOBAL=/dev/null. Create directories first; same case env/password server+clients. All other variables absent, including provider/legacy passwords, telemetry/askpass/browser/display/socket/config overrides/route/story/fastboot/Node/Bun options. No real credentials/model requests. Prefix opaque; absolute preload supplied by coordinator, never inspect it.

## Public ROOTA04 correction v1.0.2

Update plan before correction. Same five cases, ownership and environment. Every case persists actual command/cwd/sanitized env description, stdout/PTY raw, separate stderr, decoded frame, exit/signal and timeout/fallback flags, including failure paths. A01–03 additionally persist server stdout/stderr/final exit+signal and authenticated /api/info status/body before/after TUI. A04–05 retain trap identity/request list+count proving zero requests, client streams and exit1. Persist before cleanup; explicitly mark missing observations. Do not invent evidence from earlier run. Separate private raw diagnostics from concise public results.

Closing real server stdin must cause natural exit0/no signal within existing10s shutdown bound. Timeout/fallback termination fails this acceptance; fallback cleanup remains permitted to prevent leaks. Coordinator retains initial attempt and reruns corrected five cases. No extra cases/apps/production edits/new audit framework.

Normal shutdown10s starts when quit is sent/client or stdin is closed/server; it is not measured after exhausting the90s startup limit. Retain elapsed/timeout outcomes.
