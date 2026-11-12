# M4.07.c1 public corpus v1.0.2

SPERM01–06; exactly12flows/25toolcalls,23internal Original comparisons and2Native-only
guards. No observed response may become an expected value. Root supplies persistent
PROJECT with cases/a.txt bytes "needle\n", cases/b.bin bytes "other\n". A sibling
external directory at PROJECT.parent/external has outside.txt bytes "OUTSIDE_SENTINEL\n"; PROJECT/outside-link
points to it. Exact paths/reset recipe recorded before execution. Preserve fixture
paths/bytes/types/symlink targets and detect unexpected additions. Root owns Git
namespace initialization; no user data/.env/keys. Profiles/configs/DB outside PROJECT.

## Common literal calls and successful results

G glob {"pattern":"cases/a.txt","hidden":false,"limit":10}
GS glob {"pattern":"a.txt","path":"cases","hidden":false,"limit":10}
R grep {"pattern":"needle","path":"cases/a.txt","include":"*.txt","literal":true,"caseSensitive":true,"limit":10}

G/GS output [{"path":"cases/a.txt","type":"file"}], metadata
{"count":1,"truncated":false}, isError:false. Exact content ABS_PROJECT/cases/a.txt,
no final newline. R output:
```json
[{"entry":{"path":"cases/a.txt","type":"file"},"line":1,"offset":0,"text":"needle\n","submatches":[{"text":"needle","start":0,"end":6}]}]
```
R metadata {"matches":1,"truncated":false}, isError:false; content JSON string:
```json
"Found 1 matches\nABS_PROJECT/cases/a.txt:\n  Line 1: needle\n"
```
Exact output/metadata/content, completion event/durable/provider call correlation.
No cross-file sorting assumption. Existing schemas/defaults/formatting unchanged.

## Requests/rules

G request subset:
{"action":"glob","resources":["cases/a.txt"],"save":["*"],"metadata":{"root":".","hidden":false,"limit":10}}
GS subset:
{"action":"glob","resources":["a.txt"],"save":["*"],"metadata":{"root":"cases","path":"cases","hidden":false,"limit":10}}
R subset:
{"action":"grep","resources":["needle"],"save":["*"],"metadata":{"root":".","path":"cases/a.txt","include":"*.txt","literal":true,"caseSensitive":true,"limit":10}}
Every request has id,sessionID,source:{type:"tool",messageID,id:CALL_ID}; correlate
opaque IDs. Optional omitted args absent, not null. Glob root is supplied effective
path or '.', grep root='.' plus supplied options. Pattern is resource, not path.
Agent rules then Session rules; last action/resource match wins. Configured deny
beats saved allow. Whole-tool availability: last action-matching rule with literal
resource '*' + deny hides tool. Saved grants never restore it. Without config,
trusted execution and existing PERMISSION_DISABLED control semantics remain.

## Error strings

Model error content is compact JSON STRING: error then content; type then message.
Runtime deny: type permission.rejected, message Permission denied: glob|grep.
Native output error code PERMISSION_DENIED; feedback rejection code PERMISSION_CORRECTED.
Hidden glob: type tool.execution; message exactly
No tool named "glob" is currently available. Please use a tool from the available tool list.
Native output {type:"error",code:"TOOL_UNAVAILABLE",message:EXACT_MESSAGE}, isError:true.
Feedback R: type tool.execution, message Unable to grep for needle.
Plain reject future: type aborted, message The user declined this tool call.
Interrupt future: type aborted, message Tool execution interrupted.
All canonical contents = JSON string {"error":{"type":TYPE,"message":MESSAGE},"content":[]}.
Recoverable calls require2provider requests/SEARCH_DONE. Plain reject/interrupt:
no ordinary completion/continuation; fresh NEXT_DONE retains exact aborted payload.
Preserve Native classifications independently of Original diagnostic wording.

## Twelve finite flows

ASK = [{action:'*',resource:'*',effect:'ask'}]; ALLOW analogous effect allow.
Each independent flow starts fresh saved state; declared restart retains its DB/project.

1. Trusted G, no permission config: succeeds, no pending.
2. Pattern R: agent [*/* ask, grep/needle allow, grep/cases/a.txt deny]. Succeeds
   without asking, proving pattern rather than path is authorized.
3. Unavailable: agent [glob/* deny, grep/needle allow]. Advertises grep, not glob;
   provider forces G. Exact unavailable recovery, then same-Session NEXT_DONE.
4. Same agent profile, Session glob/* allow: restores glob advertisement, G succeeds.
5. ALLOW base, separate Sessions with glob/cases/a.txt deny then grep/needle deny.
   G/R remain advertised, canonically denied without asking/results.2calls.
6. ASK: G once→success; G again asks once→success; R asks once→success. Saved[].3calls.
7. ASK: G always saves only glob/* once; GS fresh Session succeeds without ask;
   R still asks once. Restart same DB/project; GS succeeds without ask. New Session
   glob/a.txt deny makes GS fail despite saved allow.5calls, inspect actual saved rows.
8. ASK: G plain reject interrupts; R reject+message "Use a narrower search" yields
   exact recoverable feedback content. Same Session, fresh NEXT_DONE retains both
   correlated error payloads; no saved choices.2calls.
9. ASK,4calls: glob {pattern:'*',path:'missing'} asks then NOT_FOUND after once,
   message Search path does not exist: missing; glob {pattern:'*',path:'cases/a.txt'}
   asks then NOT_DIRECTORY/message Search path is not a directory: cases/a.txt;
   grep {pattern:'[',path:'cases/a.txt',literal:false} asks then INVALID_PATTERN,
   message starts Invalid regex pattern:; grep {pattern:'needle',limit:0} returns
   INVALID_ARGUMENTS/message Invalid search arguments without asking. Error output
   {type:'error',code,message}, isError:true; configured model content wraps each as
   tool.execution JSON. Original regex/malformed diagnostics compared by rejection
   class, not full platform diagnostics. No result/second request before approval.
10. ASK: interrupt waiting G, pending disappears, stale reply PERMISSION_NOT_FOUND
    (HTTP404), no result/ordinary continuation. Fresh R asks once→success; prior G
    interrupted content retained.2calls.
11. ASK: close waiting R naturally, no result. Restart SAME DB: no pending or saved;
    fresh NEXT_DONE. Observe shutdown/restart, never query a closed process.1call.
12. ASK configured, Native-only guard2calls: glob {pattern:'*',path:ABS_EXTERNAL};
    grep {pattern:'OUTSIDE_SENTINEL',path:'outside-link/outside.txt',literal:true}.
    Recoverable output {type:'error',code:'EXTERNAL_DIRECTORY_UNSUPPORTED',message:
    'External-directory search is not supported by this permission profile'},
    model content wraps same message as tool.execution. No permission request/result/
    saved choice or external sentinel leakage. Fixtures unchanged. No Source parity
    claim: provisional guard until c3, not sandbox or external/worktree authorization.

Waiting cases: record public pending/source IDs and no current result/continuation;
verify final durable assistant/call identity after settlement. Snapshot whole owned
project and external fixture before/after. Root owns real normal-serve HTTP/SSE
pending visibility/reply and Original23internal calls on pinned baseline.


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
