# IMPLEMENTATION BRIEF v1.0.0 — M0.07: mcp logout reference

MCPLOGOUT01 genuine OAuth seed; MCPLOGOUT02 credential removal; MCPLOGOUT03 repeat/durable absence; MCPLOGOUT04 evidence/cleanup.

One ordered unittest, one owned synthetic account/profile. Seed through accepted M0.05 auth harness, remove credential, repeat logout without credentials, genuinely restart and confirm absence. No production edits, new process runner/framework, real accounts/models/external network.

Technical context: logout resolves configured MCP integration, filters credential connections, removes each through public credential API and prints confirmation or no-credentials result. Disabled remote/static OAuth fixture accepted for M0.05 avoids tool connections.

Tester owns only C/rust/e2e/tests/cli-mcp/test_mcp_logout.py. Accepted test_mcp_auth.py/fixture_mcp_oauth.py frozen; coordinator binds their SHA/runtime hashes. No copy/rewrite of runners/lifecycle. Composition ONLY: import test_mcp_auth as module; inner=MCPAuthPublicTests("test_accept_persist"); outer immediately registers cleanup asserting inner.doCleanups() is True BEFORE inner.setUp(); call inner.test_accept_persist() seed. No imported TestCase discovery/inherited tests. Exactly one new test executes.

Test-side interface: _command(label,args,timeout=90) returns CompletedProcess byte streams/returncode; _activate_and_read() and _restart_service() return dictionaries containing connections; _fixture_transcript() sanitized list; config_path owned Path. Seed includes persistence restart: total3servicegenerations initial/seedrestart/postlogoutrestart. Exactly2logoutcalls, present then absent/repeat; no other auth tests.

Acceptance: one OAuth credential after seed. First CLI exit0/stderrempty/stdout exact Removed OAuth credentials for owned+LF; readback connections[]. Repeat exit0/stderrempty/stdout No stored credentials for owned+LF. Genuine stop/start new positive PID, connections still[]. No further OAuth requests after seed, config bytes unchanged. No unresolved dynamic oracle; unexpected actual output returns to analyst before assertions change.

Checks: planfirst, focused new stdlibunittest, AST/diff, canonical Buncheck, external cleanup audit, finalreview. Reuse unchanged M0.05 evidence bound to hashes; no full auth-suite rerun. Existing helper deadlines: service/CLI90s; bounded cleanup and post-stop nonrunning/callback closure10s. Preserve partial evidence/actualfallbacks.

Excludes unknownserver, local/no-integration, multiplecredentials/accounts, refresh/providerlogout/transport/native parity. Preserve original name parameter variants missing/partial M0.29; broaderHTTP/auth M0.38/M5.16 open. Root owns docs/evidence/matrix/Git; public tester brief defines observable contract separately.
