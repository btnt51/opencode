# M0.18 implementation brief v1.0.7

Finite pinned-source pair handler reference. No production/helper changes. Source pair always ensures managed service, even with advertised URL override; it does not connect to that override. Technical context: pinned packages/cli/src/commands/handlers/pair.ts and commands.ts declaration. Do not forward source findings to tester.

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

Ownership: tester only rust/e2e/tests/cli-pair/test_pair.py; coordinator captures, briefs, publication/matrix, runtime/OS, Git. Root runs focused unittest, canonical check, cleanup audit; read-only reviewer after. Fresh tester public contract only, plan first, AST only.

Reuse frozen TestMcpList public operations. Preserve bootstrap config bytes, empty inventory/active state and healthy identity before stop. Complete stdout/QR/Link/fragments/passwords/Authorization/diagnostic stderr remain private/hash-bound; publish structural projections only. No models, external endpoints, browsers or messages.

Seven parser/help cases already accepted: reuse original bindings. Local url parameter residuals remain M0.29. Target matrix804/165 with969IDs and zero whole commands. Native/full-command/platform parity remains open. Failed90s captures remain failed (shorter than source120s window); successful capture is not independent acceptance.

## Public operation clarification v1.0.5

PAIR05 preservation target exactly inner.bootstrap / "opencode.json". Save actual before/after bytes privately with path/length/SHA-256, after all four calls before cleanup; require byte equality. OPENCODE_CONFIG_DIR is not this target. Persist and check actual frozen cleanup outcome. Cases, output oracles and deadlines unchanged.

## Public repair clarification v1.0.6

No new scenarios/oracles. All pair calls cwd=inner.bootstrap, reusing installed runtime. Success splitlines: QR7–29, blank30, Link31, blank32. PAIR04 matches first logical error line after ANSI removal; allow remaining diagnostics privately. Persist every preflight/operation before assertions or next operation; retain managed health PID/version/URLs while live; preserve inherited evidence namespaces. Stable health after each success. AfterPAIR01–03 before stop, repeat empty inventory/active checks and bootstrap config preservation. HTTP retains timing, known status, partial bytes/read failures before failing. Readiness retries only valid typed-health503; each request bounded by10s and remaining shared90s. Independently attempt all counter/listener/worker/service/stream cleanup stages despite earlier operation/evidence-write/cleanup errors; retain original failure and every cleanup outcome. Frozen cleanup and privacy unchanged.

## Public inventory schema clarification v1.0.7

PAIR05 GET /api/session?parentID=null&order=desc&limit=20 is paginated: require response data==[] before/afterPAIR01–03; retain/permit legitimate pagination metadata such as {"data":[],"cursor":{"previous":null,"next":null}}. Do not compare entire envelope to {"data":[]}. Active state remains {"data":{}}. Cases/preservation criteria unchanged. Previous v106-r1 run remains FAILED: allfourCLI outcomes correct but inventory envelope assertion rejected pagination; cleanup passed.
