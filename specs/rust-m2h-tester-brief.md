# M2H opt-in parallel native sessions v1.2

M2H01 — Launch: agent and serve add --max-active-sessions N, decimal digits1..8/default1. Missing/duplicate/malformed/out-of-range values exit2 before readiness/provider access. Default1 preserves M2A–M2G behavior; no schema/protocol version change.

M2H02 — Capacity: distinct sessions execute concurrently, one execution/session. Capacity counts distinct sessions owning execution OR drain intent, once each, including between drain items. Idle targets need a free slot for prompt/resume/drain/steer/update-to-steer; full means BUSY without writes/events/provider. New prompt keeps existing BUSY rules including resume:false. Same-session resume/drain/newprompt remain BUSY while owned. Same-session steer/update-to-steer joins existing ownership even at capacity. Enqueue/create/history/list/cancel/update-to-queue remain responsive at capacity. Duplicate admission succeeds inertly before capacity checks. Releasing a slot never automatically wakes unowned pending work.

M2H03 — Isolation: held A must not prevent B admission/request/completion/control when capacity permits. History, physical counts, steering allowances/promotion bounds and drain budgets are session-specific. Ordinary provider/protocol/tool/limit failures stop only that execution/drain. Interrupt only named session and its drain; known idle interrupt no-op. Terminal settlement frees non-drain ownership; stopped drain frees reservation. Per-session reply/event ordering and one normal terminal remain; no global ordering guarantee.

M2H04 — Tools/HTTP: concurrent sessions retain real JS: echo outputs and correct call/result linkage, context and provider histories without contamination. Simultaneous HTTP drains preserve original caller drainID per session, including equal callerIDs in distinct sessions, string/numeric IDs, intervening commands and rejected same-session drain. All existing commands/events/options forwarded.

M2H05 — Lifecycle: close/EOF/signals stop all scheduling and interrupt ALL owned work/drains, preserving unconsumed inbox with existing shutdown reasons and <=10s cleanup. Shutdown frames best effort. Process death/reopen marks every still-running execution interrupted/restart, retains pending modes, no automatic requests. Existing fatalstorage/internal failures stay process-fatal and stop all work; no new fault-injection API.

M2H06 — Delivery: independent new tests; retained33M2A+23M2B+13M2E+14M2F+20M2G; Rust fmt/check/all-target Clippy-Dwarnings/test/release, root Bun check/review/commit. Deterministic loopback only. Same-session joining/coalesced wake semantics, full V2 wire/Core parity and full M0/M2 remain open.

Tester owns only rust/e2e/test_m2h_parallel.py; plan first, no production inspection/introspection. Existing public launch details: specs/rust-m2a-public-contract.md, specs/rust-m2a-public-addendum.md, specs/rust-m2b-public-contract.md, specs/rust-m2b-public-addendum.md, specs/rust-m2g-tester-brief.md. max-steps/tool-policy remainavailable. Required absolute OPENCODE_RUST_BIN,OPENCODE_BUN,OPENCODE_BRIDGE_HOST; temp DB/project, valid syntheticHTTPtoken32..128 chars. From rust/: PYTHONPATH=e2e python3 -m unittest test_m2h_parallel. Socket escalation ifdenied. Unique final log exactexit/counts/duration andbinary/testhashes. Cover limit2 heldA/Bcompletion, exact8 held/ninthBUSY, slot releaseaftercompletion/failure/interrupt, capacityduplicates/admit-only, same-sessionserialization/steering, independentbudgets/histories, real simultaneoustoolresponses/linkage, HTTPconcurrentdrains originalIDs inclsameIDs acrosssessions andinterveningrequests, close/EOF/SIGTERM shutdownall <=10s and retainedpendingafterreopen, activekill/reopen bothrestart/noautoprovider. Preserve raw per-session event observations and permit interleaving. Loopback provider should match each response to distinct session-specific message markers, not assume provider arrival order. No credentials/externalcalls.

## Analyst amendment v1.1 — inherited public interface (no behavior change)

Launch agent with --db ABS_FILE --directory ABS_DIR --base-url URL --model NAME --bun ABS_FILE --host ABS_FILE, optional --timeout-ms N (100..60000/default30000), --max-steps N (1..4/default4), --tool-policy auto|none|echo-once/defaultauto, --max-active-sessions N (1..8/default1). Serve same flags plus --port N (0..65535/default0). Existing directory required. READY <=70s: {"event":"ready","protocol":"m2a/1"} for agent; serve {"event":"ready","protocol":"m2b/1","url":"http://127.0.0.1:PORT"}. Missing/duplicate/invalid launchvalues exit2 before READY/provider.

Serve needs OPENCODE_RUST_HTTP_TOKEN (32..128 ASCII [A-Za-z0-9_-]+), Authorization: Bearer TOKEN. POST /experimental/m2/command with application/json; GET /experimental/m2/events SSE. Consume connected before tested commands. Success200, INVALID_REQUEST400, NOT_FOUND404, BUSY/CONFLICT409, LIMIT_EXCEEDED413, STORAGE_FAILED500, adapter overload/SERVER_FAILED503. HTTP cross-connection receipt order unspecified; raw JSONL proves reply/event order.

Every request has id (nonempty string or safe integer). Session/item IDs [A-Za-z0-9_-]{1,64}. Replies {id,ok:true,result} or {id,ok:false,error:{code,message}}. All session commands carry sessionID:

| op | Additional fields | result |
|---|---|---|
| session.create | none | {sessionID} |
| session.prompt | itemID,text,resume? | {sessionID,itemID} |
| session.enqueue | itemID,text | {sessionID,itemID} |
| session.steer | itemID,text | {sessionID,itemID} |
| session.resume | none | null |
| session.drain | maxItems? | null |
| session.inbox.update | itemID,delivery | null |
| session.inbox.cancel | itemID | null |
| session.inbox.list | none | [{itemID,text,delivery}] |
| session.history | none | History below |
| session.interrupt | none | null |
| close | no session required | null |

Text nonempty <=65536 UTF8bytes. prompt.resume defaults true, false admit-only. Enqueue always admit-only; new enqueue/steer rejects any resume field. delivery exactly queue|steer. Drain maxItems is optional integer1..32/default32, bool/null/fraction/outofrange INVALID_REQUEST. Identity is COMMAND id, no separate drainID/limit request field.

Drain events: drain.started {event,sessionID,drainID:COMMAND_ID}; drain.stopped {event,sessionID,drainID:COMMAND_ID,reason:empty|limit|failed|interrupted|history_limit|shutdown,delivered:INTEGER,code:null|ERROR_CODE}. Count started executions including failed/interrupted, not mid-execution promotions. limit beats simultaneous empty; failed code executionerror, history_limit LIMIT_EXCEEDED, otherwise null. One normal pair, stopped after last execution terminal; empty pair0 never arms futurework. Shutdown delivery best effort.

Execution events all have event,sessionID,itemID: execution.started; text.delta {step,content}; tool.completed {step,callID,name:echo,content}; execution.completed {steps}; execution.failed {code}; execution.interrupted {reason}; inbox.promoted {itemIDs:[IDs],afterStep:N} with root itemID/initial afterStep0. Empty deltas allowed. Scope to matching root/session/physicalstep.

History {sessionID,messages,inbox:[{itemID,text}],lastExecution:null|{itemID,status,reason,steps}}. Status running|completed|interrupted|failed, reason null|user|shutdown|restart|failurecode. Physicalsteps include failed/interrupted requests, exclude tools, remainmonotonic aftersteering. User messages retain itemID, assistant toolcalls/results matching IDs. Echo output JS: + text. Max-steps limits allowanceepoch. Auto tool_choiceauto everyrequest; none tool_choicenone, rejects toolcalls. Echo-once forced {"type":"function","function":{"name":"echo"}} on physicalrequest1, laternone evenaftersteering; missingfirst/latercalls PROVIDER_PROTOCOL beforeJS/persistence; invalidargs TOOL_FAILED.

Exact public sources: specs/rust-m2a-public-contract.md, specs/rust-m2a-public-addendum.md, specs/rust-m2b-public-contract.md, specs/rust-m2c-public-contract.md, specs/rust-m2c-policy-public-contract.md, specs/rust-m2e-tester-brief.md, specs/rust-m2f-tester-brief.md, specs/rust-m2g-tester-brief.md. Ownership/testoperations unchanged. M2H concurrency overrides earlier globalsingle-execution restrictions.

Public drain example: {"id":"d","op":"session.drain","sessionID":"s","maxItems":2} => {"id":"d","ok":true,"result":null}.

## Analyst amendment v1.2 — completion observations and reliable run tracking

No production semantics or acceptance changes. Captured provider request proves started, not completion; opening its response gate only permits progress. Await the matching session/root terminal event AND terminal history before asserting capacity release or terminal counts. If no drain reservation remains, the FIRST valid subsequent start must succeed; do not retry BUSY until it disappears.

Capacity2 witness: keep A held, start B, require fresh empty-inbox C BUSY with no state/events/request. Release ONLY B and await B completion while A remains held. Then explicitly start C. Pending unowned work never auto-starts on slot release; A must remain running until released.

Preserve actual raw JSONL receive order and scope by sessionID/root itemID/physicalstep/drainID. Observing request2 does not imply completion. Wait for matching terminal before counting exactlyone, with bounded subsequent observation; preserve reply-before-caused-events and exclude earlier/unrelated executions. Use provider histories for session-specific JS: echo/call/result linkage; serialized JS calls are compatible with model parallelism.

Fix missing provider initialization only in owned HTTP fixture; register/cleanup EVERY spawned child even if setupfails. Keep readiness/concurrency/drain assertions, do not skipcases. Wait with bounded deadlines consistent with provider timeout; sleep/gate/request arrival aren't completion signals.

Pollingtimeout/truncation is not termination: re-poll SAME livehandle; restart only on authoritative terminal state or intentional documented cancellation. Each finalrun gets NEW unique log; exact command/environmentpaths, observed exit/count/failures and unittest duration from THAT log, binary/testhashes. Coordinator hashes production source; tester never reads it. No behavior weakening/new writepaths.
