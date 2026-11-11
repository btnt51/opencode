# IMPLEMENTATION BRIEF v1.0.4 — M0.06: settled mcp list reference

MCPLIST01 empty; MCPLIST02 configured/connected ordering; MCPLIST03 failed transport; MCPLIST04 evidence/isolation/cleanup.

Three owned directory profiles share one isolated config/home/state and owned managed service: empty mcp.servers; connected local stdio servers zulu then a; broken local stdio fixture exits23 upon initialize without replying. No production edits, models, accounts or external network.

CLI ensures its managed service and lists current-directory MCP inventory, sorts names localeCompare and pads to maximum length. Inventory reads do not wait for asynchronous transport startup. Observe settled statuses through public HTTP before CLI; cold pending timing is excluded. Empty/connected output is source-defined. Failed SDK error and final exit/stderr require coordinator capture; never derive expected error dynamically from tested HTTP.

Tester owns C/rust/e2e/tests/cli-mcp/test_mcp_list.py and fixture_mcp_list.py if needed. Production ownership none. Coordinator owns runtime capture/docs/evidence/matrix. Existing owned test helpers may be reused. Preserve other work and protected user artifacts.

Capture stage: tester first returns plan and reusable stdio fixture. Coordinator installs approved runtime in three owned dirs, declares configs, starts one service, activates each location and polls public /api/mcp to specified terminal statuses, then invokes P mcp list. Capture streams/exit/transcripts; settle failed oracle with paired addendum before final assertions. Capture is not acceptance.

Acceptance: final three cases, genuine initialization for connected and failed servers, unchanged config, stable service identity, public stop and child cleanup. Record partial observations and actual fallback on failure. Follow specs/rust-m0r1-source-runtime.md. Focused suite, AST/diff, canonical Bun check, external cleanup audit, final review. CLI30s, settled polling60s, service commands90s, post-stop nonrunning witness10s.

Excludes auth-status variants, remote transports, tool execution, reconnect/retry, cold inventory timing, broad platform/general options and native parity. Reuse accepted help case. Only finite M0.06 matrix handler operation closes. Public behavior is defined separately in tester brief.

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

Root problem is test infrastructure reliability; application/three profiles unchanged. Correct process launching with supported stdlib subprocess arguments; bound every wait including fallbacktermination. Preserve partial output and actual reaped/unreaped facts on deadline exhaustion. Coordinator runs one harmless Python-child launch/capture smoke through corrected helper before application suite; plumbing only, not replacement for three cases.
