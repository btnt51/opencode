# IMPLEMENTATION BRIEF v1.0.2 — M0.03.i: root permission modes

ROOTI01 default prompting; ROOTI02 three autoaccept flags; ROOTI03 explicit denial preserved; ROOTI04 evidence, isolation and cleanup.

One finite reference unittest with four ordered phases against immutable baseline B: no flag, --auto, --yolo, --dangerously-skip-permissions. Each opens a different empty titled session through real production TUI. No model or tool execution.

Normative public contract is the companion tester brief. Permission creation returns its initial policy decision immediately; an ask remains POST result under autoaccept. Approval is independently established through permission.replied event reply:once and removal from pending requests.

Root accepts the three spellings; latter two are hidden aliases. Session route automatically answers pending requests once in autoaccept mode. Explicit denied requests never enter pending queue. Public permission creation exercises this boundary without provider calls or fabricated events.

No production changes expected or authorized. Tester owns C/rust/e2e/tests/cli-root-tui/test_root_permission.py, may reuse existing test helpers in that directory. Coordinator owns briefs, runtime inputs, evidence and qualification. Preserve unrelated changes/protected fixtures.

Reuse accepted source-dev fixture: pinned CLI bunfig/tsconfig, dependency projection B/packages/cli/node_modules, isolated configuration/state and genuine serve --stdio. Existing RootTUITests setup/preflight/server helpers available as test-side interfaces; add permission-specific terminal driver rather than changing earlier selector behavior.

Acceptance: all four phases meet ROOTI01–04. Default visibly requests approval and stays pending until controller rejects. Every flag replies once without controller approval input. Each independently confirms explicit denial. Empty history/inbox and inactive execution demonstrate no agent execution.

Require tester plan first, then all four phases. Affected F regression only if shared session-terminal/setup/accounting changes; otherwise bind/reuse unchanged accepted evidence. Python AST, diff review, canonical root bun run check, coordinator cleanup audit and final independent review. Root executes apps/checks; no unrelated full TUI rerun.

Excluded: persistence, actual tool authorization/execution, permission UI keyboard interactions, providers, prompt/continue, native implementation/Rust parity claims. Parent M0.03 open.

## v1.0.1 — public active endpoint and transient UI

Active execution check is authenticated GET /api/session/active, HTTP200 JSON {"data":{}} throughout this no-execution scenario. /api/session/status is not the specified endpoint.

For flagged phases, no confirmation keys/controller reply restricts test inputs: controller neither approves through keyboard nor calls reply endpoint. Transient permission UI is allowed and retained, never rejected by a broad negative frame regex. Acceptance remains matching permission.replied reply:once and subsequent empty pending list.

All other v1.0.0 requirements and scope unchanged.

## v1.0.2 — existing acceptance clarified

Scope remains four phases. Only default must expose matching pending request. Flagged phases may approve before first pending read; require matching permission.replied reply:once and eventual empty pending list.

Within90s wait for complete selected-frame predicate: title in rightmost42columns plus owned cwd and footer commands in same frame. Partial render is not readiness.

Every phase/failure path retains outcome, elapsed time, available streams, frames and public observations. Every path attempts server stdin close and observes natural exit0 within10s; failure explicit, fallback never normal success. SSE observer shutdown bounded; its failure/timeout recorded and must not prevent server cleanup. No extra scenarios/regression runs.
