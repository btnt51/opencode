# TESTER BRIEF v1.0.4 — M0.05: mcp auth

Plan first. Own only C/rust/e2e/tests/cli-mcp/fixture_mcp_oauth.py, then test_mcp_auth.py after capture gate settles. No production, credential-storage or private-capture inspection. Public runtime: C/specs/rust-m0r1-source-runtime.md.

MCPAUTH01 accept/persist;02 reject;03 pending CLI SIGINT;04 evidence/cleanup. Three independent owned profiles, genuine CLI/service/loopback fixture, no real accounts/browser launch/tools/models.

Owned opencode.json:
{"mcp":{"servers":{"owned":{"type":"remote","url":"ORIGIN/mcp","disabled":true,"oauth":{"client_id":"MCPAUTH_CLIENT","auth_server_metadata_url":"ORIGIN/metadata"}}}}}

Configure P service set hostname 127.0.0.1; set port PORT; set password SYNTHETIC; service start. Discover U through service status URL+LF; service get password returns private password+LF. Basic username opencode. Activate GET /api/integration?location%5Bdirectory%5D=ENCODED_CWD. GET /api/mcp with same query returns {location,data:[{name:owned,integrationID,...}]}. GET /api/integration/ID returns {location,data:{id,name,methods,connections}}: OAuth method, initial connections[].

Fixture routes:
- /metadata returns HTTP 200: issuer ORIGIN, authorization_endpoint, token_endpoint, response_types_supported:[code], grant_types_supported:[authorization_code], token_endpoint_auth_methods_supported:[none], code_challenge_methods_supported:[S256].
- /mcp returns HTTP 401, WWW-Authenticate: Bearer; retain initialize request.
- /authorize validates client_id MCPAUTH_CLIENT, response_type code, state, loopback redirect URI and S256 challenge. Controller HTTP client acts as browser.
- Accept returns HTTP 302 and redirects with original state and fixture code. /token validates grant/code/client/redirect and SHA256 verifier against challenge;200 {access_token:SYNTHETIC_ACCESS,token_type:Bearer}.
- Reject returns HTTP 302 and redirects with original state,error access_denied,error_description MCPAUTH_REJECTED. No token request. No DCR/external metadata needed.

MCPAUTH01 P mcp auth owned stdout begins:
Authorize owned in your browser. This window will close automatically.
AUTHORIZATION_URL
Drive accept; final Authenticated with owned+LF. Public data.connections contains {type:credential,id:OPAQUE,label:STRING,method:oauth}. Restart service, rediscover/reactivate; require same returned ID.
MCPAUTH02 drive reject: no success line, diagnostic Authentication failed: MCPAUTH_REJECTED, no token/connections.
MCPAUTH03 after printed URL send SIGINT without visiting it; bounded reap, no token/connections. This does not prove server-attempt cancellation.

CAPTURE GATE: tester first writes fixture only; root captures output/exit/streams; analyst settles BOTH briefs before final assertions/test module. No private captures or reviewer diagnoses forwarded. Fixture interface: start(mode:accept|reject|pending) returns object with origin:str, transcript()->list[dict], stop()->None. Ready loopback before return; bounded shutdown safe after partial use. Record request method/path/status and validation booleans; unexpected requests explicit. Exclude tokens/auth codes/verifiers from public snapshots; private evidence separately if needed.

Preserve streams, HTTP/configuration hashes, timing and failure outcomes; never inspect credential files. Publicly stop service and prove stopped/nonrunning plus callback listener closed. Limits: service90s, URL90s, callback completion15s, SIGINT10s, post-stop10s. Root runs focused suite/checks/audit/review. Name variants M0.29; broader HTTP/cancel M0.38, capabilities M0.37, authentication M5.16, transport M5.15 remain open. No native parity. M0.34 is media.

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
