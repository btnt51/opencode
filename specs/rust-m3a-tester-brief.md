# M3A durable claims and managed restart recovery — public tester v1.4

Public interfaces: specs/rust-m2h-tester-brief.md v1.2 and listed public contracts, except changes below. Test CLI/JSONL/HTTP only.

M3A01 — Agent/serve add `--restart-recovery off|managed` (defaultoff), `--recovery-max-attempts N` (digits1–10/default10, either mode). Invalid/missing/duplicate options exit2 before READY/provider. Default reopen inert: running becomes interrupted/restart; shutdown stays shutdown. Off relinquishes ownership; later managed cannot resurrect it. Legacy profiles without recovery never autorun.

M3A02 — Completion/failure/user interruption prevent restart. Close/EOF/SIGINT/SIGTERM/SIGKILL preserve recoverability under managed. Second live opener DB_BUSY/no provider request. Temporary profiles only.

M3A03 — Managed resumes unfinished owned busy periods AFTER READY, capped by max-active-sessions. Additional claims wait without losing work/attempts; new execution cannot displace them. Attempts durable before recovery observation/provider, including killed recovery. Limit1 permits firstrestart; killing it makes nextstartup exhaust without provider work. Default10. Completion resets for later independent busy period. Changed model/base-url/max-steps/tool-policy with outstanding claims fails startup1 RECOVERY_CONFIG_MISMATCH before READY/provider; original values allow recovery. Timeout/max-active/attemptlimit may change.

M3A04 — Originalroot resumes, no duplicate user. Provider history has committed assistant spans/complete echo call-result pairs once, excludes partial text. Uncommitted effects mayrepeat. Request/event steps and lastExecution.steps cumulative. Epoch allowance,128requests,32promotions,accumulatedoutput,drainmaximum survive. Abandoned requests consume allowance. Echo-once forced only physical1. Committed stop causes no redundant request. Retain queue/steer modes and cancellations.

M3A05 — `recovery.started {sessionID,itemID:string|null,attempt}` for permittedattempt. Each appends exact sequenced system message: “The server restarted while you were working. Continue from where you left off without repeating completed work.” History-size failure LIMIT_EXCEEDED. Active root repeats execution.started, existing terminals. Exhaustion emits `recovery.failed {sessionID,code:"RECOVERY_EXHAUSTED",attempt}`; active lastExecution fails, between-item preserves completed lastExecution. Drains repeat drain.started original callerID; stopped delivered cumulative (resumedroot once). Exhaustion stops failed/RECOVERY_EXHAUSTED. HTTP numeric/string IDs; SSE no replay guarantee.

M3A06 — Named interrupt cancels waiting/active recovery only. Same-session resume/drain BUSY. Read/enqueue/list/cancel responsive. Preserve inherited M2H BUSY rules for prompt including resume:false. No auto wake of unowned work.

M3A07 — Plan first. Own only rust/e2e/test_m3a_recovery.py. No production reading/search/introspection. Public docs allowed above. Standard-library deterministic gated loopback tests; absolute OPENCODE_RUST_BIN/OPENCODE_BUN/OPENCODE_BRIDGE_HOST; synthetic token. Run from rust/: `PYTHONPATH=e2e python3 -m unittest test_m3a_recovery`. Cover JSONL/HTTP, crash/shutdown,between-item drain,parallelclaims,exhaustion/reset,limits/default. Await matching terminals/history. Report unique logs,exactcommands,binary/testhashes,exit/count/duration. Poll same livehandle through termination; timeout/truncation is not death. No credentials/externalcalls. Other agents share workspace; preserve their files. Missing publiccontractquestions to coordinator/analyst, never inspect production to guess.

## Analyst amendment v1.1

M3A01/03: Configuration mismatch rejects only managed recovery. Off abandons claims even with changed model/base-url/max-steps/tool-policy. Verify no provider, then managed no resurrection.

M3A03/04: Max-active may change concurrency only; request/epoch/promotion/output/drain budgets persist. Waiting claims charge attempts only on selection.

M3A03 default10 example: tool-policy none/max-steps4, start held root, admit one steer, kill/wait. For each of ten managed restarts, finish its first request successfully; pending steer forces continuation/reset. Hold next request, admit another steer, kill/wait. At most21 physical requests/11 promotions. Startup11 exhausts attempt11 before provider; ten notices, cumulative counts, retained unconsumed work. Parsing alone is insufficient.

M3A04: No public pause between drain items. A crash may retain a completed item or an already-started successor. Assert no duplicate committed inputs/results, correct continuation, cumulative delivered, original ID and unchangedmaximum. Preserve observations; exact between-item timing remains runtime-unproven; reviewer supplies separate atomicity evidence.

M3A05: Complete serialized history array limit524288 UTF-8bytes. Notice {seq:N,role:"system",content:EXACT_NOTICE}, nextseq/no itemID. Include array punctuation/fields/sequence-digit overhead. ASCII compact JSON separators=(",",":") gives applicable length. Equality succeeds; overflow LIMIT_EXCEEDED without notice/provider. Calculate from public history, never storage.

M3A07: Own also rust/e2e/fixtures/m3a-legacy.sqlite. Generate opaque fixture via provided old publicCLI, --directory /tmp, unique tempDB, held loopbackrequest, SIGKILL/wait, byte-copy/hash only. No SQLite inspection/editing. Commit fixture; routine tests/CI copy it and reopen --directory /tmp. Oldgenerator absence must not skip coverage.

## Analyst amendment v1.2

M3A07 / retained HTTP: HTTP/SSE disconnect cannot cancel admitted execution. Complete submitted command MAY commit despite lostresponse; closingimmediately does not proveadmission. After provenadmission, same-item/session retry succeeds and preservesoriginalpayload even when replacement isinvalid. Keep all v1.1 guarantees; no runtime scopechange.

Additional ownership rust/e2e/test_m2b_http.py, ONLY affected lost-POST fixture/test. May read this publictestmodule and publiccontracts; production/other-source restrictions unchanged. Submit PLAN beforeediting. Use a transparentlocalhostproxy: forwardPOST, observe successful upstreamadmissionresponse, discard before anyclientresponse. Confirm item via publichistory, then malformedretry mustsucceed/originalpayload unchanged. Keep response-loss assertion; do not accept eitheroutcome afterprovenadmission. Clean everyproxy/connection/process. Fix evidenceofadmission, do not demand everyunobservedPOST commit or weaken admitted-item retry.

## Analyst amendment v1.3 — independent qualification

Runtime contract unchanged. Updated PLAN before edits. Add deterministic public cases:

M3A04 epoch: max-steps1/tool-policy none, hold request1, kill/wait. Managed restart fails root LIMIT_EXCEEDED with steps1, no provider2. Verify terminal history; another managed reopen remains inert.

M3A04 promotions: max-steps4/tool-policy none, hold rootrequest1, admit31 steers. Finish1, observe promotion, hold2, kill/wait. Managed request3 held: admit one additionalsteer, finish3. Expect original-root LIMIT_EXCEEDED, cumulative steps3 and no original-root request4 or extra-item promotion. The retained wake starts a distinct successor: extra item promotes once afterStep0, fresh steps1, successful request4; total4 requests. Settled history preserves original32 inputs plus the successor input once each. This isolates promotion cap below128requests.

M3A05 drain: JSONL numericcommandID, multiplequeueditems, maxItems2or3, recovery-max-attempts1. Hold firstrootrequest, kill/wait. Recoveryattempt1 issuesrequest, hold/kill/wait. Next managed startup emits recovery.failed attempt2/codeRECOVERY_EXHAUSTED, fails active root, drain.stopped originalnumericID/delivered1/reasonfailed/samecode. No furtherprovider; laterqueueditems pending. Another managed reopen inert provesrelease. JSONL gives startupobservations; no crossadapter case required.

M3A07 cleanup: affected M2B proxy upstream connection closes in finally on everyoutcome. Preserve admission/lostresponse assertions. Await realterminals/history. Run newaffected/proxychecks then expanded fullM3A, report completedexit/count/duration. No hiddenpause/faultAPI ornewsemantics.

## RETAINED-COMPAT promotion amendment v1.4

COMPAT03 supersedes the earlier pending33/no-request4 promotion example, consistently with the existing M3C recovery public subbrief. Explicitly hold request1 through all31 acknowledgements, then request2, crash and recover held request3. User33 cannot enter the exhausted original root; its retained wake runs a distinct successor with initial promotion afterStep0, fresh steps1 and exactly one successful request4. Release gates explicitly; caller deadlines must cover deliberate holds. Other original-root budgets remain unchanged.

## COMPAT05 policy clarification

Shutdown interruption and process death preserve managed recovery claims. Direct graceful close/EOF followed by managed reopening remains recoverable under M3A02. The separate COMPAT05 inertness check requires an intermediate physical/off reopening, which relinquishes the claim: SIGKILL yields restart reason; graceful close/EOF retains shutdown reason. Never infer inertness from graceful shutdown alone.
