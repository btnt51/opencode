# M3A durable claims and managed restart recovery — implementation v1.4

M3A01 — Agent/serve add `--restart-recovery off|managed` (default off) and `--recovery-max-attempts N` (decimal digits1–10/default10, either mode). Invalid/missing/duplicate arguments exit2 before readiness/provider. Preserve protocol versions/default behavior. Off terminalizes unfinished work with existing restart semantics, clears recovery ownership and never requests providers. Legacy databases without checkpoints remain inert even under managed.

M3A02 — Write-ahead claim before owned execution. Persist root, continuation phase, physical requests, allowance epoch, promotion/output counters, execution policy and drain original public ID/delivered/maximum. Cover between-item drain reservation. Release/reset attempts atomically on busy-period completion/failure/user interruption; preserve on shutdown/death. Existing exclusive SQLite ownership suffices; competing opener DB_BUSY/no recovery. No clustered ownership/new lock.

M3A03 — After READY recover every claim respecting max-active-sessions; waiting recovery reserves ownership and cannot be displaced by new execution. Selected claim durably increments attempts before notices/events/provider. Permit1 through configuredmaximum; next selection fails RECOVERY_EXHAUSTED, releases/reset accounting. Completed busy periods never accumulate attempts. Max-active/timeout/attemptlimit may change. Outstanding claims with changed model/endpoint/max-steps/tool-policy fail startup1 RECOVERY_CONFIG_MISMATCH before READY/provider and leave claims unchanged.

M3A04 — Resume original root from committed history/checkpoint, no re-admission/repeated committed assistant/tool pairs. Discard partial spans. Persist cumulative physical requests/epoch allowance/128-request bound/32-promotion bound/output cap/drain budget. Abandoned requests consume recorded allowance. Frontier transitions atomic: committed stop never produces another model request. Persist original policy; echo-once forced only physical1. Uncommitted effects remain at-least-once.

M3A05 — `recovery.started {sessionID,itemID:string|null,attempt}` after permitted counter commit. Append one sequenced system message per permitted recovery: “The server restarted while you were working. Continue from where you left off without repeating completed work.” History-size failure LIMIT_EXCEEDED. Active root repeats execution.started; cumulative steps. Drain repeats drain.started with original public drainID, eventual cumulative delivered (resumed root counts once). Exhaustion: `recovery.failed {sessionID,code:"RECOVERY_EXHAUSTED",attempt}`; active root normal execution.failed/history failure; drain stopped failed/samecode. Between-item exhaustion preserves completed lastExecution.

M3A06 — Waiting/active recovery counts as owned for BUSY; named interrupt cancels either plus drain. Read/enqueue/list/cancel controls responsive. Preserve inherited M2H BUSY rules for prompt including resume:false. Preserve retained suites. Same-session joining/wakes, V2 wire parity, jobs/children and full M0/M2/M3 remain open.

M3A07 — Production owner: rust/cli/src/agent.rs, serve.rs, main.rs, supporting modules under rust/cli/src/. No new dependencies expected. Preserve isolated DB identity/version compatibility. Rust fmt/check/all-target Clippy-Dwarnings/test/release offline;115 retained plus independent M3A; root Bun check/review/commit. No paid calls/user data. Coordinator owns README/briefs/status/migration/CI; tester owns rust/e2e/test_m3a_recovery.py. Do not edit tests/briefs/agentsettings; others share workspace, preserve their edits.

Technical evidence: TS execution/restart/store own write-ahead claims, managed-only sweep, default10 durable accounting. Rust currently loses drain/checkpoint counters and marks running interrupted on open. Serve must persist original external IDs independently of transient request correlation.

## Analyst amendment v1.1

M3A01/03: Policy compatibility checks apply only to managed recovery. Off relinquishes ownership without provider work even with changed model/base URL/max-steps/tool-policy; subsequent managed cannot resurrect it.

M3A03/04: Max-active may change concurrency without changing persisted per-root allowances, physical counts, promotion/output limits or drain maximum/delivered. Waiting attempts charge only on selection. Default10 permits attempts1–10; selection11 exhausts before notice/provider. Parsing alone does not qualify default10.

M3A04/07: Runtime must demonstrate cumulative drain delivery/continuation across crashes. Terminal observation cannot deterministically pause between items. Reviewer separately verifies atomic completed-stop, committed-tool-pair and between-item reservation transitions. Report static evidence separately; exact boundary timing is not runtime-proven.

M3A05: Complete serialized history array including notice/seq <=524288 UTF-8 bytes. Equality accepted; overflow LIMIT_EXCEEDED without notice/provider. Permitted attempt already charged; ordinary failure releases claim. Notice shape {seq,role:"system",content:EXACT_NOTICE}, no itemID.

M3A07: Tester additionally owns rust/e2e/fixtures/m3a-legacy.sqlite. Generate solely through prior public M2H CLI /tmp/opencode-m3a-legacy/rust/target/release/opencode-rust with --directory /tmp, unique tempDB, held loopback request, SIGKILL then wait. Opaque byte-copy/hash only, no SQLite inspection/edit/synthetic schema. Commit fixture; CI uses it without oldbinary/skips. Coordinator owns docs/CI.

## Analyst amendment v1.2

M3A07 / inherited M2B: HTTP/SSE disconnect cannot cancel admitted execution. A complete submitted command MAY commit despite lost response; submission alone does not prove admission. After proven admission, same-session item retry succeeds with original payload even if replacement is otherwiseinvalid. No runtime scopechange.

Tester additionally owns rust/e2e/test_m2b_http.py ONLY affected lost-POST fixture/test, alongside M3A paths; plan first. Establish admission via public observation. Transparent loopback proxy may observe successful upstreamresponse then discard it before clientdelivery; publichistory confirmsitem before malformedretry. No productionchange required.

## Analyst amendment v1.3 — independent qualification

All runtime requirements unchanged. M3A04 requires independent persisted-epoch and promotion-bound checks below competing limits: max-steps1 abandoned request exhaustion; promotion33 rejection after recovery with fewer than128 physical requests. M3A05 requires numeric drainID recovery-exhaustion evidence: cumulative delivered, failed/code terminal, retained inputs and released claim. M3A07 retains owner paths; affected M2B proxy must close upstream in finally on success/failure/exception. Run affected then expanded full suite; missing/interrupted runner never qualifies. No new pause/fault/runtime API.

## RETAINED-COMPAT promotion amendment v1.4

COMPAT03 supersedes the earlier pending33/no-request4 promotion example, consistently with the existing M3C recovery public subbrief. Explicitly hold request1 through all31 acknowledgements, then request2, crash and recover held request3. User33 cannot enter the exhausted original root; its retained wake runs a distinct successor with initial promotion afterStep0, fresh steps1 and exactly one successful request4. Release gates explicitly; caller deadlines must cover deliberate holds. Other original-root budgets remain unchanged.

## COMPAT05 policy clarification

Shutdown interruption and process death preserve managed recovery claims. Direct graceful close/EOF followed by managed reopening remains recoverable under M3A02. The separate COMPAT05 inertness check requires an intermediate physical/off reopening, which relinquishes the claim: SIGKILL yields restart reason; graceful close/EOF retains shutdown reason. Never infer inertness from graceful shutdown alone.
