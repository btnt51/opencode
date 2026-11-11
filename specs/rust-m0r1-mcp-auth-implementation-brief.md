# IMPLEMENTATION BRIEF v1.0.4 — M0.05: mcp auth

MCPAUTH01 grant/persistence; MCPAUTH02 rejection; MCPAUTH03 pending CLI interruption; MCPAUTH04 evidence/isolation/cleanup.

Three isolated owned profiles exercise real pinned CLI → managed service → loopback OAuth fixture. No production edits, real accounts, paid providers or tool execution. CLI prints instructions and URL, polls, and neither launches a browser nor exposes attempt ID. SIGINT characterizes CLI interruption, not server OAuth-attempt cancellation.

A disabled remote still registers its OAuth integration. Static client_id and explicit local auth_server_metadata_url avoid DCR/external metadata and post-login MCP execution. Genuine PKCE callback/token exchange and credential persistence remain required. Public integration connection metadata proves state; never inspect credential storage. Accepted credential ID must survive a real service restart. Rejected/interrupted profiles retain no credential connections.

Production ownership: none. Tester owns only C/rust/e2e/tests/cli-mcp/fixture_mcp_oauth.py and test_mcp_auth.py. Coordinator owns runtime inputs, captures, documents and matrix reconciliation. Public tester brief is normative.

Staged capture gate: tester submits plan, writes only fixture_mcp_oauth.py; coordinator imports it for initial public captures. Analyst then settles BOTH briefs’ exact output/exit oracles through public addendum. Same tester writes final test_mcp_auth.py; private captures, source findings and reviewer reports are never forwarded.

Fixture interface: start(mode: accept|reject|pending) returns OAuthFixture with origin:str, transcript()->list[dict], stop()->None. Start waits for loopback readiness; stop closes/reaps owned resources safely after partial use. Pending controller never visits authorize. Snapshots expose method/path/status and sanitized client/state/redirect/code/PKCE validation booleans; record unexpected requests explicitly. Exclude tokens/codes/verifiers; retain private evidence separately if needed.

Success instructions/final line are source-defined. Rejection logical diagnostic: Authentication failed: MCPAUTH_REJECTED. Exact failure wrapping/exit and SIGINT streams/exit require capture, which is not acceptance. Pending callback may remain after SIGINT; service stop must release it. Retain that limitation.

Three settled branches, complete CLI/HTTP/configuration evidence and bounded cleanup required. Service commands90s, authorization URL90s, completion15s after callback, SIGINT reap10s, post-stop nonrunning/callback-closed witness10s. Plan first, focused tests, AST/diff, canonical Bun, coordinator cleanup/generation audit, final review. Approved runtime and unchanged help/parser evidence reused.

Residuals: name/options M0.29, server OAuth HTTP/cancellation M0.38, capabilities M0.37, MCP authentication M5.16, transport M5.15. DCR/refresh/real browser/platform breadth remains open. M0.34 is media, not MCP. No native parity claim.

Operation notation clarification: canonical metadata path is `/metadata`, returning HTTP200; `/metadata200` was compressed path/status notation, not a second route. Configuration auth_server_metadata_url remains ORIGIN/metadata. No additional scenario or protocol alias is required.

## v1.0.2 — public capture settled, final test stage authorized

Port input is an owned available integer 1–65535; port0 is invalid. Earlier coordinator setup failure remains separate.

Integration method predicate: {id:OPAQUE,type:oauth,label:owned}. Credential connections: type:credential, method:oauth, same returned ID after genuine restart.

Accept: exit0/no signal/fallback, stdout instructions+LF, authorization URL+LF, Authenticated with owned+LF; stderr empty.
Reject: exit1/no signal/fallback, instructions+URL only (LF), stderr contains exact line Error: Authentication failed: MCPAUTH_REJECTED. Complete stderr bytes/framework diagnostics are not public oracle.
Pending SIGINT: exit130 (not negative signal return), no fallback, instructions+URL only (LF), stderr empty.

Accept transcript: one POST /mcp → HTTP 401 (initialize), GET /metadata → HTTP 200, GET /authorize → HTTP 302, POST /token → HTTP 200; all protocol/PKCE validations true; one credential with same ID after restart. Reject: first three requests, no token/credential. Pending: first two only, no authorize visit/token/credential. No unexpected/registration requests; config bytes unchanged.

Capture observed callback release for accept/reject, listener retained after pending CLI interruption. Record this characterization; SIGINT is not server-attempt cancellation. Every branch must have callback listener closed after public service stop. This limitation is not a new native feature requirement.

Initial capture is not final acceptance. Fixture stage is complete; final test_mcp_auth.py may now be written after its public test plan is approved. All prior scope/checks unchanged.

## v1.0.3 — service URL and read-error clarification

Three cases unchanged. Service status prints a valid owned loopback HTTP URL plus LF; trailing slash is not required (for example http://127.0.0.1:33199 plus LF). Parse and validate owned host/nonzero port; join endpoint paths correctly with or without a trailing slash.

Read errors retain actual read-failure outcome, available partial output and timing. Do not classify as normal completion or timeout without evidence. Record subsequent fallback/reaped outcomes separately. Existing MCPAUTH04 reliability only; no new production requirement or fault scenario.

## v1.0.4 — callback browser status

Accept authorization redirect reaches the loopback callback and returns HTTP200. Reject redirect carrying error=access_denied and error_description=MCPAUTH_REJECTED reaches the callback and returns HTTP400, the expected authorization-rejection response, not a fixture transport failure. Retain redirect and callback observations; no blanket 2xx requirement for reject. Reject still requires CLI exit1, exact logical stderr line, no success line, no token exchange, no credential and callback closure. The same three branches remain; this settles an omitted oracle without weakening rejection criteria.
