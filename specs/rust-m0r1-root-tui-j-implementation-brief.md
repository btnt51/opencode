# IMPLEMENTATION BRIEF v1.0.1 — M0.03.j: explicit session-selection errors

ROOTJ01 unknown valid session ID; ROOTJ02 invalid ID; ROOTJ03 preservation/evidence/cleanup.

Two real-TUI reference cases, immutable B, no models/prompts: P --server U --session ses_rootj_missing; P --server U --session rootj-invalid. Independent owned client state, genuine source server, accepted source-development runtime. Public HTTP establishes neither identifies a session. No production changes.

Root accepts session as text and enters session route. IDs require prefix ses with no further format requirement. First reaches missing-session handling; second fails public request validation. Synchronization failure displays error toast, closes failed selection and returns Home when no other tabs. Neither is early usage error.

ROOTJ01 public GET /api/session/ses_rootj_missing =>404 SessionNotFoundError, matching sessionID and message Session not found: ses_rootj_missing. TUI should show message then Home. ROOTJ02 public status400, but exact serialized error/toast needs bounded initial coordinator capture before freezing oracle. Do not invent strings or use generic negative-frame assertion.

Production paths:none. Tester owns ONLY C/rust/e2e/tests/cli-root-tui/test_root_session_errors.py. May reuse existing test helpers unchanged. Coordinator owns initial qualification capture/records and saving analyst brief updates.

Acceptance: both errors visibly characterized; eventual Home; normal quit0; unchanged session inventory/sentinel; no messages/inbox/activeexecution; stable healthy serveridentity. Retain failures. Natural server stdin EOF exit0 within10s required.

Reuse accepted runtime/helper contracts with hashes. Plan first; both new cases required; F/A only if their shared behavior changes. AST/diff, canonical bun run check, cleanup audit/finalreview. No unrelated rerun/nativeparity; parent M0.03 open.

ROOTJ02 exact error-body/toast unresolved: coordinator capture, then analyst revises BOTH briefs before dependent final assertions.

## v1.0.1 — public invalid-ID oracle settled

Initial coordinator capture is not final acceptance. Authenticated GET /api/session/rootj-invalid =>HTTP400 JSON:
{"_tag":"InvalidRequestError","message":"Expected a string starting with \"ses\"\n  at [\"sessionID\"]","kind":"Params"}

Normative decoded message is `Expected a string starting with "ses"` followed by newline and two spaces then `at ["sessionID"]`. TUI must visibly render both lines (terminal whitespace/borders need not match JSON formatting). Establish Home at same time or after visible error, within90s: Ask anything…, owned cwd/footer commands in same frame. Toast disappearance not required. Preserve chronological frames.

Public runtime companions supplied to tester: C/specs/rust-m0r1-root-tui-e-tester-brief.md (runtime/auth/lifecycle/error evidence) and C/specs/rust-m0r1-root-tui-f-tester-brief.md (session APIs/PTY). Existing owned test helpers available; no production or private capture access needed. Two-case scope/preservation/normal exits/focused checks unchanged. No unresolved oracle remains.
