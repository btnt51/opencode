# TESTER BRIEF v1.0.1 — M0.03.j: explicit session-selection errors

ROOTJ01 unknown; ROOTJ02 invalid; ROOTJ03 preservation/cleanup. Plan first. Own only supplied C/rust/e2e/tests/cli-root-tui/test_root_session_errors.py; existing tests may be read/reused. Never investigate production.

Coordinator supplies immutable baseline P and accepted source-dev companion: exact bunfig/tsconfig/dependencyroot, clean env/Basic auth/sourcepreflights/genuine serve --stdio/PTY/VT/cleanup. Unchanged public contracts normative.

Independent owned client states, no saved tabs; one genuine owned server; no prompt/provider config.160×30:
1. P --server U --session ses_rootj_missing.
2. P --server U --session rootj-invalid.
TUI errors, not immediate usage exits.

Create sentinel POST /api/session {"title":"ROOTJ_SENTINEL","location":{"directory":"ABS_CWD"}} =>200 {data:SessionInfo}, retain returnedID. Before/after each: GET /api/session?directory=ENCODED_CWD&parentID=null&order=desc&limit=20 unchanged IDs/title/location. Sentinel detail200, messages /api/session/ID/message?order=asc&limit=20 =>{data:[],cursor:...}, inbox=>{data:[]}. GET /api/session/active=>200 {"data":{}}. GET /api/info retains local/PID/ownedURL.

ROOTJ01 separate GET /api/session/ses_rootj_missing=>404 JSON _tag:SessionNotFoundError, sessionID:ses_rootj_missing, message:Session not found: ses_rootj_missing. Visible matching TUI message then eventual Home within90s. Home predicate in same frame: Ask anything… composer prefix, owned cwd and footer commands.

ROOTJ02 capture gate: separate GET /api/session/rootj-invalid=>400. Coordinator retains complete JSON body/actual error frames then eventual Home. Exact validation-envelope/toast assertions await public clarification; don't guess/infer from production.

After Home Ctrl-X then q=>exit0/no signal within10s from Ctrl-X. Retain raw bytes/frames/client-server streams/HTTP/timings/exits even failures. Independent probes aren't CLI request traces. Every path closes serverstdin; naturalexit0<=10s, fallback separate. Both new cases, affected regressions only. Coordinator checks/audit/review.

## v1.0.1 — public invalid-ID oracle settled

Initial coordinator capture is not final acceptance. Authenticated GET /api/session/rootj-invalid =>HTTP400 JSON:
{"_tag":"InvalidRequestError","message":"Expected a string starting with \"ses\"\n  at [\"sessionID\"]","kind":"Params"}

Normative decoded message is `Expected a string starting with "ses"` followed by newline and two spaces then `at ["sessionID"]`. TUI must visibly render both lines (terminal whitespace/borders need not match JSON formatting). Establish Home at same time or after visible error, within90s: Ask anything…, owned cwd/footer commands in same frame. Toast disappearance not required. Preserve chronological frames.

Public runtime companions supplied to tester: C/specs/rust-m0r1-root-tui-e-tester-brief.md (runtime/auth/lifecycle/error evidence) and C/specs/rust-m0r1-root-tui-f-tester-brief.md (session APIs/PTY). Existing owned test helpers available; no production or private capture access needed. Two-case scope/preservation/normal exits/focused checks unchanged. No unresolved oracle remains.
