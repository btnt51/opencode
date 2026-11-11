# M0.18 public tester brief v1.0.7

One ordered stdlib unittest, four pair calls; final writing GO after coordinator routing. Owner ONLY rust/e2e/tests/cli-pair/test_pair.py. Plan first; AST only, root runs applications. No production/helper source reads, no external endpoints/models/browser.

## Final contract PAIR01–PAIR05

PAIR01: healthy owned loopback service, P pair. Advertised URLs match authenticated GET U/api/info; this fixture expects one URL. Username opencode, password mcp-list-test-password. Link origin equals advertised origin, path /connect; decode unpadded base64url UTF-8 JSON fragment and require exactly {"username":"opencode","password":"mcp-list-test-password"}.
PAIR02: P pair --url HTTP://127.0.0.1:PORT/owned%20directory/// advertises http://127.0.0.1:PORT/owned%20directory; Link drops pathname for /connect. Owned HTTP counter receives zero requests.
PAIR03: P pair --url https://127.0.0.1:PORT/advertised/ advertises without trailing slash despite no usable TLS; Link uses /connect. Separate owned TCP counter accepts zero connections. Both overrides preserve managed health PID/URLs/version.
PAIR04: public stop → observe stopped → start owned loopback HTTP responder → publicly configure its nonzero port → P pair. Every fixture request promptly returns HTTP/1.1 404 Not Found, Content-Length:0, Connection:close, then closes. Keep responder alive through cleanup; prove operational afterward; retain method/path/status. Zero requests before explicit proof is permitted. Natural exit1, empty stdout, logical stderr line exactly Error: Timed out waiting for the background service to start (ANSI stripped). Remaining trace private. Ceiling150s; captured123.898s is not performance guarantee. Application internal timeout is expected; harness timeout fails.
PAIR05: evidence, bounds, independent cleanup, config/session preservation and privacy below.

PAIR01–03: ceiling30s, natural exit0. Every CLI/preflight/service call must start and reap; no harness timeout/signal/fallback. Exact success stdout is LF-join of these entries plus LF:
```
["", "  URLs      "+URL, "  Username  opencode", "  Password  "+PASSWORD,
 "", "  Scan to pair", "", QR_BLOCK, "", "  Link      "+LINK, ""]
```
QR_BLOCK:23 rows, each47 characters including two-space indent; only U+0020/U+2580/U+2584/U+2588, with visible blocks. Presentation only; independently decode printed Link, no independent QR decoding claim. Default stderr exactly `  Run `opencode service set hostname 0.0.0.0` to access the service remotely.\n\n`; override stderr empty.

## Public operations and evidence

Approved public companions: specs/rust-m0r1-source-runtime.md and specs/rust-m0r1-session-delete-tester-brief.md v1.0.2 (helper operations only). Import module test_mcp_list; compose TestMcpList("test_three_profiles"), register inner.doCleanups with outer assertTrue, inner.setUp(), profile_roots={"empty":inner.root/"project"}, bootstrap=profile_roots["empty"], _configure_environment(), _install_runtime(). Do not pre-create bootstrap; install once. Read ROOT_* inputs from parent os.environ. Run full source-status argv verbatim and P --version; persist before assertions.

_run(argv,cwd,timeout=30,extra_env=None,input_text=None) fields: process_started,exit,stdout,stderr,timed_out,reaped,signal,elapsed_seconds,completed_monotonic,completed_at_utc. _service_command(args,timeout=90) excludes service prefix. Mark service_maybe_started before start/ensure. Hold reserved nonzero port through setters; release before start. Basic auth opencode:mcp-list-test-password; health flat version local,pid positive int,urls includes U,paths.tmp string; extras allowed. Readiness90s, each request10s/remaining, valid typed503 retries only. Preserve status/partial bytes/read failure.

Persist complete evidence before assertions in ROOT_TUI_ARTIFACT_DIR/pair-public-evidence.json. Preserve inherited namespaces/profiles.empty.cwd; include managed health pid/version/urls while live for root OS witness. Original file is PRIVATE. Preserve actual bootstrap config bytes unchanged and empty session inventory/active map before stop. Cleanup continues independently after errors; frozen helper public stop90 plus stopped witness10 cannot be weakened. Keep occupied responder active through cleanup. All raw stdout/QR/Link/fragments/passwords/Authorization/diagnostic stderr private/hash-bound; root sanitizes publication. Retain partial output before fallback; bounded waits. Root command from rust/e2e with approved PYTHONPATH: python3 -B -m unittest discover -s tests/cli-pair -p test_pair.py -v.

## Public operation clarification v1.0.5

PAIR05 preservation target exactly inner.bootstrap / "opencode.json". Save actual before/after bytes privately with path/length/SHA-256, after all four calls before cleanup; require byte equality. OPENCODE_CONFIG_DIR is not this target. Persist and check actual frozen cleanup outcome. Cases, output oracles and deadlines unchanged.

## Public repair clarification v1.0.6

No new scenarios/oracles. All pair calls cwd=inner.bootstrap, reusing installed runtime. Success splitlines: QR7–29, blank30, Link31, blank32. PAIR04 matches first logical error line after ANSI removal; allow remaining diagnostics privately. Persist every preflight/operation before assertions or next operation; retain managed health PID/version/URLs while live; preserve inherited evidence namespaces. Stable health after each success. AfterPAIR01–03 before stop, repeat empty inventory/active checks and bootstrap config preservation. HTTP retains timing, known status, partial bytes/read failures before failing. Readiness retries only valid typed-health503; each request bounded by10s and remaining shared90s. Independently attempt all counter/listener/worker/service/stream cleanup stages despite earlier operation/evidence-write/cleanup errors; retain original failure and every cleanup outcome. Frozen cleanup and privacy unchanged.

## Public inventory schema clarification v1.0.7

PAIR05 GET /api/session?parentID=null&order=desc&limit=20 is paginated: require response data==[] before/afterPAIR01–03; retain/permit legitimate pagination metadata such as {"data":[],"cursor":{"previous":null,"next":null}}. Do not compare entire envelope to {"data":[]}. Active state remains {"data":{}}. Cases/preservation criteria unchanged. Previous v106-r1 run remains FAILED: allfourCLI outcomes correct but inventory envelope assertion rejected pagination; cleanup passed.
