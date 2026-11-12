# M4.07.c1 public tester brief v1.0.3

SPERM01–06: permission-aware search, whole-tool availability, exact pattern-based
requests, decisions/persistence/lifecycle, provisional external guards. Mandatory
finite12flows/25calls in rust-native-search-permission-public-corpus.md.

Own ONLY /home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e/tests/native-search-permission/test_search_permission.py.
Plan FIRST, await GO. Author runnable stdlib unittest; execute ONLY AST/static.
No production/source/helper/other-test/diff/private-capture/DB read, search,
introspection or hashing. Approved normal import/call Agent ONLY via
rust-native-jsonl-agent-api.md; do not inspect its implementation. Public wire and
operation details in rust-native-search-permission-test-operation.md.

Inputs absolute ROOT_SEARCH_PERMISSION_RUST_BIN/BUN/HOST/PROJECT_DIR/ARTIFACT_DIR
and ROOT_SEARCH_RG_BIN. Root supplies persistent owned project plus external fixture.
Launch RUST_BIN agent --db FRESH_DB --directory PROJECT_DIR --base-url LOCAL/v1
--model local-search-permission --bun BUN --host HOST --step-accounting logical
--restart-recovery managed --tool-policy search --search-binary RG --max-active-sessions 2
--max-steps 4 --timeout-ms 5000. Permission profiles add --permission-config ABS_JSON
with {projectID,agentRules}. Trusted control omits flag. Distinct DB per concurrent
process; reuse DB only for declared restart. Compatible Agent pooling permitted,
but independent flows must not share saved grants accidentally.

Provider emits exact declared glob/grep call, then SEARCH_DONE for its correlated
tool result; newest fresh user marker returns NEXT_DONE before old history matching.
Wait for current provider arrival before advertisement assertions. Match current
Session/item/call/event window; never select historical first errors/calls.
Use session.prompt resume:true. Pending permission exposes source identity;
do not assume assistant persistence before settlement. Verify final durable source
message/call identity and content after settlement.

Ordinary Session replies/settlement15s; Form/permission controls2s. Settlement uses
one absolute15s from relevant admission/decision ACK; history uses remaining budget,
no separate2s cap or deadline reset on running reply. Record each poll before next.
READY70s, natural Agent close10s with reply.ok/exit0/no fallback/errors/all cleanup
flags true. Independently attempt every Agent/provider/socket/thread/pipe/reader/
DB cleanup even on failures; retain actual outcomes and partial evidence.

Persist original-comparison-inputs.json v1.0.0 before assertions: literal args/rules,
fixtures/reset recipes, separate expected/actual fields, full fixture snapshots,
controller traces/events/history/provider windows/timings, failure partials/cleanup.
Root owns production hashes/apps/Original/HTTP/OS; supplied provider bodies private
and hash-bound. Do not delete persistent fixtures before Original. Do not inspect
user .env/keys or use external models. All trusted search behavior unchanged.
Root pairs23internal calls; two external guards are explicitly Native-only.
M4.07.c2/c3 and full-parent acceptance remain open. Shared workspace role restrictions
are not OS/source isolation; do not claim strict source confidentiality.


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


## Amendment v1.0.3 — Original observation transport

Native expectations and tests remain unchanged. G omits path; its exact pending
metadata is {"root":".","hidden":false,"limit":10}, with valid list/get responses.
Coordinator-owned Original comparison may use authenticated permission.asked SSE
when its list endpoint returns the recorded400 for omitted optional metadata.
Subscribe and await server.connected before admission, match data by Session and
source.id, then reply using data.id (not outer event ID) via real HTTP. Require
empty pending list after settlement. Retain400 and event evidence separately;
missing/disconnected event evidence cannot qualify. No arguments, counts, Native
assertions, deadlines or ownership change.
