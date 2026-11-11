# TESTER BRIEF v1.0.1 — M0.03.e

Return plan first. Public CLI/HTTP only; no production source/process internals/databases.

**ROOTE01:** missing password. **ROOTE02:** wrong password. **ROOTE03:** refused endpoint. **ROOTE04:** accurate evidence/cleanup.

## Runtime

Reuse supplied source prefix and accepted source-development fixture/environment: actual HOME, owned test-home/XDG/config/temp/cwd, exact supplied runtime files and package-local alias B/packages/cli/node_modules. No dotenv/unrelated config/provider credentials/update/model fetches/installed-service operations.

Install runtime before preflights; run before servers:

```
Bun --no-env-file ABS_SOURCE_ENTRY service status → stopped\n
SOURCE_PREFIX --version → opencode vlocal\n
```

Both exit0/empty stderr. First lacks explicit preload.

Start real pinned server: SOURCE_PREFIX serve --stdio --hostname 127.0.0.1 --port 0. Fresh synthetic correct password, stdin kept open; parse stdout JSON {url}. Basic username opencode.

## Exact cases

| ID | CLI/client environment | Required result |
| --- | --- | --- |
| E01 | PREFIX --server U; remove OPENCODE_PASSWORD and OPENCODE_SERVER_PASSWORD from client only | Exit1/no signal/timeout, empty stdout; stderr contains Server at U did not provide a compatible V2 health response |
| E02 | Same; wrong synthetic OPENCODE_PASSWORD, legacy absent | Same result/logical diagnostic |
| E03 | PREFIX --server V; both password vars absent | Exit1/no signal/timeout, empty stdout; stderr contains Could not reach server at V |

Use non-PTY clients, separate stdout/stderr. No renderer output/successful TUI expected.

U stays genuine/healthy. Before/after E01/E02 correctly authenticate /api/info:200/unchanged PID/version local. Separately probe with each client's credentials:401/empty body. Label independent HTTP probes; they do not establish CLI request count/headers/route trace.

V is owned bound-but-not-listening loopback port reserved throughout E03. Record address/lifetime/transport failure. Do not assert invented HTTP status/body.

## Evidence/cleanup

Persist exact argv/cwd, sanitized env changes, streams, exit/signal/timeouts, HTTP statuses/bodies/failures. Full stderr may contain private diagnostic details: retain privately, publish only logical message/redacted summary. No guessed full-byte stderr expectations; coordinator first capture records formatting.

After cases public managed status stopped+LF. Close real-server stdin, require naturalexit0/no signal within10s. Client90s. Fallback cleanup cannot qualify. Coordinator verifies cleanup; retain failures.

Write only C/rust/e2e/tests/cli-root-tui/**; preserve existing cases. No forwarder/synthetic health/framework/broader M0.03 acceptance.

## Paired clarification v1.0.1 — required gate

Required runtime checks: all E01–E03 plus A04/A05 early-error regressions.
Other accepted A/B/C/D evidence may be reused only if their test bodies, relevant
helpers, runtime fixtures and production inputs remain unchanged. Expand affected
checks if touched. An unrelated added method/branch alone does not require
repeating unaffected TUI cases. Completion also requires canonical Bun check,
Python AST/diff checks, coordinator cleanup audit and final reviewer approval.
E01–E03 acceptance requirements above remain unchanged.
