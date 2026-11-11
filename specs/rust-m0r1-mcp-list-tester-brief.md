# TESTER BRIEF v1.0.4 — M0.06: settled mcp list reference

Plan first. Own only tests/cli-mcp/test_mcp_list.py and fixture_mcp_list.py under supplied C/rust/e2e. Existing owned tests may be reused; production inspection prohibited.

Follow supplied specs/rust-m0r1-source-runtime.md. Install approved runtime in owned root/empty, root/connected, root/failed; share isolated global config/home/state and one owned managed service. No external credentials/models/network.

Configure service publicly with P service set hostname 127.0.0.1, set port PORT (owned available1–65535), set password SYNTHETIC, start. service status prints owned loopback HTTP URL U+LF (slash optional), get password is private output; Basic username opencode.

Each dir has opencode.json. MCPLIST01: {"mcp":{"servers":{}}}. MCPLIST02 servers inserted zulu then a, each {type:"local",command:[ABS_PYTHON,ABS_FIXTURE,"connected",ABS_TRANSCRIPT]}. MCPLIST03 broken uses mode "failed".

Public stdio fixture: JSON-RPC2.0, JSON object per LF. Connected initialize response preserves request ID type and requested protocolVersion: {jsonrpc:"2.0",id:REQUEST_ID,result:{protocolVersion:REQUESTED_VERSION,capabilities:{tools:{}},serverInfo:{name:"mcplist-fixture",version:"1"}}}. Respond tools/list result {tools:[]}; accept notifications/initialized; stay alive until stdin closes. Log requests separately from protocol stdout. Failed mode logs initialize then exits23 without response. Unexpected requests explicitly logged; no invented responses.

Readiness: authenticated GET /api/integration?location%5Bdirectory%5D=ENCODED_DIR activates. GET /api/mcp same query => {location:{directory:DIR,...},data:[{name,status,integrationID?:STRING}]}. Poll within60s, retaining intermediate observations: empty data[]; both connected statuses {status:"connected"}; broken {status:"failed",error:STRING}. Invoke P mcp list from each dir only once settled.

Expected empty stdout exactly "No MCP servers configured\n". Connected exactly "✓ a     connected\n✓ zulu  connected\n". Both exit0/stderr empty subject to initial capture confirmation. Failed stdout one line "✗ broken  failed: CAPTURED_ERROR\n"; coordinator capture must settle exact error/exit/stderr before final assertions. Do not derive expected CLI error from tested HTTP response.

MCPLIST04: retain argv/cwd/runtime hashes/streams/exits/timings, HTTP observations and fixture transcripts including failures. Config bytes unchanged; public /api/info version/PID/URLs stable across cases. Stop service publicly and prove nonrunning/all fixture children reaped; record actual fallback. Limits CLI30s, service90s, post-stop witness10s. Coordinator runs capture/final suite/checks/audit/review; no unrelated accepted suite rerun.

## v1.0.1 — shared runtime and fixture identity

Three profiles unchanged. Each fixture transcript starts with public PID, mode and startup timestamp. Connected mode records stdin_closed and intended exit0; failed mode records intentional_exit code23 after initialize. Intent does not replace actual exit evidence. Coordinator binds PID to OS generation identity and verifies cleanup; tester need not inspect production internals.

Run source-status stopped+LF and version preflights once from owned bootstrap cwd BEFORE shared service start. Install/hash-verify approved runtime bytes/projection in every profile dir. Service need not stop between profiles.

Activation retry: only HTTP503 with complete JSON object code service_starting/service_stopping; max5attempts,200ms between,10s/request. Other statuses, malformed bodies, service_failed, transport failure or exhausted retry fail setup and remain recorded. Existing deadlines/evidence/cleanup unchanged.

## v1.0.2 — captured output oracles; final test authorized

Initial capture is not final acceptance. All three CLI invocations require exit0 and empty stderr. Exact stdout, with actual LF: empty "No MCP servers configured\n"; connected "✓ a     connected\n✓ zulu  connected\n"; failed "✗ broken  failed: Connection closed\n". Hardcode Connection closed; never derive expected CLI error from contemporaneous HTTP.

Connected transcripts establish initialize → notifications/initialized → tools/list, followed by stdin_closed during shutdown. Failed fixture records initialize and intended exit23; intent remains separate from actual process observations. Failed PID may be absent at first coordinator observation: preserve published PID/transcript/available OS facts, require final absence, do not claim an unobserved live-generation witness. Connected children require live-generation and post-stop cleanup evidence. Shared service/config/scope/other checks unchanged.

## v1.0.3 — standard-library test operation

Use Python stdlib unittest, no pytest dependency. From C/rust/e2e with supplied runtime env/PYTHONPATH: python3 -B -m unittest discover -s tests/cli-mcp -p test_mcp_list.py -v. Test owns temp acquisition/lifecycle; register cleanup immediately so setup/assertion/evidence failures release owned service/children/roots. Evidence outside disposable roots. Once-only source-status preflight must exit0 with exactly stopped+LF and empty stderr. No scenario/oracle/acceptance changes.

## v1.0.4 — launcher root-problem recheck

Valid argv must launch via supported stdlib process-capture operation. EVERY process wait including fallbackcleanup has finite deadline; no indefinite wait after termination. On exhaustion preserve available stdout/stderr, timeout/fallback actions and actual reaped/unreaped state; no invented exit. Cleanup failure visible, independent resource cleanup still attempted. Coordinator runs one harmless Python-child smoke through command helper to verify launch/capturedoutput/exitaccounting before application suite. No new application fault scenario or weakened criterion.
