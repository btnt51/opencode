# IMPLEMENTATION BRIEF v1.0.1 — M0.03.e

**ROOTE01:** explicit connection without password fails with pinned diagnostic.
**ROOTE02:** wrong password fails likewise, preserving server.
**ROOTE03:** refused loopback fails with transport diagnostic.
**ROOTE04:** retain actual CLI/HTTP observations and prove owned cleanup without claiming unobserved request traces.

## Finite catalog

P=verified source CLI prefix; U=genuine owned pinned server; V=owned refused loopback endpoint.

| ID | Invocation/environment | Required result |
| --- | --- | --- |
| E01 | P --server U; both password variables absent | Exit1/empty stdout; stderr contains Server at U did not provide a compatible V2 health response |
| E02 | P --server U; wrong synthetic primary password, legacy absent | Same outcome/diagnostic; server unchanged |
| E03 | P --server V; both password variables absent | Exit1/empty stdout; stderr contains Could not reach server at V |

No signal/timeout/TUI/managed-service startup. No repetition of flag conflict or version warning.

## Technical context

Real pinned server rejects unauthenticated requests with empty HTTP401. Root reaches generic incompatible-health diagnostic, not tagged-error friendly password messages. Refused transport maps to transport diagnostic. Freeze logical messages, not guessed full stderr formatting; reporting may include private stacks. Coordinator initial capture retains actual complete streams. Unexpected semantic outcomes return to analyst before correction.

## Runtime/public observations

Reuse accepted source-development runtime: exact pinned bunfig/tsconfig, B/packages/cli/node_modules, owned roots, actual HOME, clean env, updates/model fetching disabled; no dotenv/provider credentials.

Preflight before servers: Bun --no-env-file ABS_BASELINE_ENTRY service status => stopped+LF, P --version => opencode vlocal+LF, both exit0/empty stderr. Install runtime before preflights.

Start genuine baseline P serve --stdio --hostname 127.0.0.1 --port 0, synthetic correct password, open stdin; parse JSON {url} readiness.

For E01/E02, independently probe /api/info with same missing/wrong credentials:401/empty body. Correct Basic opencode:SECRET before/after probes:200, unchanged source/local identity. These are separate HTTP observations, not captures of CLI requests. No proxy/fabricated response.

For E03, keep owned loopback port bound without listening during invocation. Record refused fixture lifetime/address; no HTTP response/status exists.

## Ownership/checks

No production edits. Tester owns only C/rust/e2e/tests/cli-root-tui/**, reuses existing helpers; coordinator owns execution/evidence/external cleanup. Baseline unchanged. Client90s; server shutdown after stdin EOF10s, naturalexit0/no signal. Fallback never qualifies. Retain failures/all helper outcomes; owned managed status remains stopped. Focused new cases/affected existing regressions; no framework/models/sessions/native work/parent M0.03 closure.

## Paired clarification v1.0.1 — required gate

Required runtime checks: all E01–E03 plus A04/A05 early-error regressions.
Other accepted A/B/C/D evidence may be reused only if their test bodies, relevant
helpers, runtime fixtures and production inputs remain unchanged. Expand affected
checks if touched. An unrelated added method/branch alone does not require
repeating unaffected TUI cases. Completion also requires canonical Bun check,
Python AST/diff checks, coordinator cleanup audit and final reviewer approval.
E01–E03 acceptance requirements above remain unchanged.
