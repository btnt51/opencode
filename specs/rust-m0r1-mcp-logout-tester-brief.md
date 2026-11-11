# TESTER BRIEF v1.0.0 — M0.07: mcp logout reference

Plan FIRST. Own only tests/cli-mcp/test_mcp_logout.py under supplied C/rust/e2e. Accepted helpers frozen; production/private credential storage/implementation inspection prohibited. Use provided helper API without reading its implementation. No new runner/lifecycle/framework/dependency.

Use specs/rust-m0r1-source-runtime.md and accepted public specs/rust-m0r1-mcp-auth-tester-brief.md. Coordinator supplies frozen SHA bindings for helper/fixture/runtime; all operations use owned disabled remote/static OAuth integration owned, synthetic loopback only, no real credentials/models/network.

MCPLOGOUT01 seed: composition ONLY, import test_mcp_auth as MODULE. Instantiate inner=test_mcp_auth.MCPAuthPublicTests("test_accept_persist"). Immediately register outer cleanup asserting inner.doCleanups() is True BEFORE inner.setUp(). Then inner.setUp(); inner.test_accept_persist(). This is authorized genuine OAuth seed with its accepted restart, not discovery of other auth tests. Exactly one NEW ordered unittest executes, no inherited reject/pending tests.

Provided test-side API:
- inner._command(label,args,timeout=90) returns CompletedProcess with byte stdout/stderr and returncode.
- inner._activate_and_read() returns dictionary containing connections.
- inner._restart_service() returns dictionary containing fresh connections and verifies changed positive service PID.
- inner._fixture_transcript() returns sanitized list.
- inner.config_path is owned config Path.
- inner.public is safe incremental evidence dictionary, inner._write_public() saves it; add safe result records before assertions. Raw sensitive streams remain private in existing facilities.

Require exactly one OAuth credential after seed: connection {type:"credential",id:OPAQUE,label:STRING,method:"oauth"}. Store ID private/hashed only. Public reads use authenticated /api/mcp?location%5Bdirectory%5D=DIR for integrationID then /api/integration/ID samequery; detail envelope {location,data:{id,name,methods,connections}}. No credential-file/DB reads/fabricated responses.

MCPLOGOUT02: _command with args ["mcp","logout","owned"]. Exact exit0, stderr b"", stdout b"Removed OAuth credentials for owned\n". Actual readback connections[].

MCPLOGOUT03: identical command again: exit0, stderr b"", stdout b"No stored credentials for owned\n". Then _restart_service(): new positive PID, connections[]. Total3servicegenerations: initial/seedrestart/postlogoutrestart; exactly2logoutcalls. LF in expected strings is actual LF, not literal backslash-n.

MCPLOGOUT04: snapshot config bytes and sanitized transcript after seed; require unchanged config/no further OAuth requests after both logouts and restart. Preserve actual stdout/stderr/exit/timings/readbacks/transcript/config hashes on success/failure; actual fallback/reap facts. Cleanup failure fails outer test. Existing helper90s CLI/service bounds, post-stop closure/nonrunning10s; coordinator verifies OS generations/callback/fixture closure. No helper edits or extra fault scenarios.

From C/rust/e2e with supplied env/PYTHONPATH: python3 -B -m unittest discover -s tests/cli-mcp -p test_mcp_logout.py -v. Coordinator runs focused suite/checks/audit/review. General name/parser variants stay M0.29, broader HTTP/auth M0.38/M5.16 and full native parity open.
