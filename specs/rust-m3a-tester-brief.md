# M3A durable claims and managed restart recovery — public tester v1.1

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
