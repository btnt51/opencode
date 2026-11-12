# M4.07.c1 implementation brief v1.0.3

SPERM01–06: genuine permission gates for native glob/grep. C HEAD6ef4059cfe;
Original B pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Parent M4.07 PARTIAL;
c2 parsed shell and c3 external_directory/worktree parity remain; M4.08 separate.

SPERM01: allow --permission-config with logical --tool-policy search. Preserve
accepted no-config trusted behavior, schemas and result formatting.
SPERM02: agent→Session ordering and whole-tool availability independently for
both tools, reusing accepted question semantics. Forced hidden call produces
recoverable canonical tool.execution/TOOL_UNAVAILABLE, no request/search, normal
SEARCH_DONE continuation and fresh NEXT_DONE.
SPERM03: validate args, resolve target/scope, authorize action=tool name,
resources=[pattern], save=["*"]. Exact metadata in public corpus. Pattern is the
resource, not path. Ask precedes target existence/type errors, regex execution
and search; no result/continuation before approval.
SPERM04: reuse once/always/reject/feedback, project-scoped saved grants,
configured deny precedence, interruption/close. Preserve event/history/provider
content. Saved glob permission must not authorize grep.
SPERM05: configured search provisionally limited to configured directory. Reject
lexical outside targets and targets whose resolved existing ancestor escapes its
canonical root, including outward directory symlink. Exact recoverable guard in
public corpus. Trusted no-config search unchanged. This is not external-directory
parity or a race-resistant sandbox; c3 remains mandatory.
SPERM06: finite12flows/25toolcalls: Native first, then Root Original23internal
calls after independent reset. Two external guards Native-only and disclosed.
Full observations, same-process follow-ups, bounded independent cleanup.

Technical context: current search stat/spawn precedes any gate; relocate boundary.
Reuse permission::available and Gate. Permission-enabled search failures require
canonical model-error wrapping and glob/grep action/message mapping; preserve
read/write/patch/question. Public corpus/error annex is normative.

Production writes ONLY rust/cli/src/agent.rs, agent/logical.rs, agent/search.rs,
agent/permission.rs. No new dependency, TS executor, permission API or formatter
change. Preserve normal-serve pending routes, TUI none-only guard, Forms and shell
process group/pipe isolation. Ask before essential extra paths.
Tester owns ONLY rust/e2e/tests/native-search-permission/test_search_permission.py.
Other workers are present; preserve their work. NEVER read/stage/delete protected
rust/e2e/fixtures/native-instructions/baseline-observations.json; preserve tools
pycache. No tests/briefs/settings edits by implementer. Formatting/static only;
Root runs build/apps/Original/HTTP/OS, fmt/clippy/Cargo, canonical Bun and affected
search/permission/Form regressions, then reviewer. Do not mark parent/c complete.


## Amendment v1.0.1 — structured messages and test-operation identity

For runtime denial/feedback, Native output is {type:"error",code,message},
isError:true. Code PERMISSION_DENIED for denial, PERMISSION_CORRECTED for feedback.
Glob output.message is `Unable to find files matching PATTERN`; grep is
`Unable to grep for PATTERN`. Thus G denial leaf is
`Unable to find files matching cases/a.txt`, GS is `Unable to find files matching a.txt`,
R is `Unable to grep for needle`. Model content is asserted separately: configured
deny wraps permission.rejected / Permission denied: TOOL; feedback wraps
 tool.execution / the corresponding leaf. Do not equate distinct output/model messages.
No production change merely to satisfy an unsupported output.message assumption.

session.interrupt(awaitSettlement:true) is an ordinary Session operation with15s
limit; permission list/get/reply controls remain2s. Same-DB restart preserves exact
model, baseURL and other recovery-bound configuration identities. Keep the same
owned provider server/endpoint alive across Agent close/restart; update declared
response routes as necessary. Changed-endpoint restart does not satisfy the flow.
Preserve recovery mismatch protection, all12flows/25calls, cleanup and prior checks.


## Amendment v1.0.2 — flow11 idle boundary

After same-DB restart verifies no pending/saved request, call
session.awaitIdle {sessionID:S} with one15s deadline; require {ok:true,result:null}
before admitting fresh NEXT. Persist reply/timing. Then verify fresh item identity,
its new provider request and NEXT_DONE. Original counterpart uses authenticated
POST /api/experimental/session/S/wait ->204 before fresh admission.
This synchronizes the fixture with existing managed recovery/default-steer semantics;
it does not add recovery coverage, change root accounting or expand deadlines.
All12flows/25calls and prior v101 assertions remain unchanged.


## Amendment v1.0.3 — Original pending-list serialization limitation

Original comparison may obtain pending requests from authenticated permission.asked
SSE only when the pending-list endpoint returns the recorded400 InvalidRequestError
for omitted optional metadata. Preserve exact arguments; do not patch Original or
add path. Subscribe GET /api/event, await server.connected before admission, match
data by Session and source.id call ID, and reply using data.id through the real HTTP
reply endpoint. After settlement require the valid empty pending list. Preserve400
and event evidence separately. No Native change: list/get must return valid omitted
optional fields. All23 internal calls remain; Original pending-list API parity is
not established by this fallback. Missing/disconnected event evidence cannot qualify.
