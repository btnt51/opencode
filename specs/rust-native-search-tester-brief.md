# M4.02 public tester brief v1.0.2

SEARCH01–06 native glob/grep; exact shared schema/corpus rust-native-search-public-corpus.md. Own ONLY rust/e2e/tests/native-search/test_search.py. PLAN FIRST. Author runnable black-box runtime integration tests; you validate authored source by AST/static checks only, ROOT executes apps/tests. Do not inspect production/helper/other-test/private DB/source/diffs. Public operation companion rust-native-jsonl-test-operation.md and approved M2A sections02/04/07 +M3C03–04 govern JSONL.

Inputs ROOT_SEARCH_RUST_BIN, ROOT_SEARCH_BUN, ROOT_SEARCH_HOST, ROOT_SEARCH_PROJECT_DIR, ROOT_SEARCH_ARTIFACT_DIR, ROOT_SEARCH_RG_BIN are absolute supplied paths. Project is persistent owned /tmp outside repository. Launch ROOT_SEARCH_RUST_BIN agent --db freshABS_DB --directory ROOT_SEARCH_PROJECT_DIR --base-url LOCAL_PROVIDER/v1 --model fixture --bun ROOT_SEARCH_BUN --host ROOT_SEARCH_HOST --step-accounting logical --restart-recovery managed --tool-policy search --search-binary ROOT_SEARCH_RG_BIN --max-steps 4 --timeout-ms 5000.

Use one reused search agent, FRESH SESSION per call; separate none-policy process/freshDB. Register cleanup before READY and clean partial launch failures independently. One stdout dispatcher retains correlated replies/events; timestamp receipt before disk. Public close/reap≤10s, close all pipes/join readers; retain partial diagnostics and actual cleanup even after failures. Invocation≤40s; search deadline30s. RootOSwitness.

For each case create/admit/resume via JSONL, local OpenAI SSE first emits exactly one glob/grep tool call, choice index0/finish tool_calls/DONE. Next request must contain matching persisted tool content/callID; return SEARCH_DONE/stop/DONE. Exactly two provider requests for success/recoverable error, no retry. After errors admit fresh text →NEXT_DONE with one fresh provider request in SAME session/process, not cached terminal history.

Completion {event:'tool.completed',sessionID,itemID,callID,name,content,output,isError,metadata}. Output arrays and metadata exact annex. History content/callID matches; optional event metadata may persist, but provider messages must exclude metadata/output/isError. Defaultlimit100, unknown properties ignored at execution, declared schemas unchanged.

No cross-file lexical/mtime order promised. Preserve actual arrays/order; complete sets compared as full matching rows. Single-file order/prefix exact; derive model formatting from actual result order. Emptyglob/grep success output[]/falseerror/false truncated with exact No files found/No matches found and count/matches0. Native errors exact code/sanitized message; original compares same rejection class, not diagnostic bytes.

Before assertions incrementally save original-comparison-inputs.json {version,cases}; every caseID/tool/arguments/expected, fixtureRecipe/fixturePaths/environment and actual events/history/provider windows/snapshots/timings/cleanup. Keep expected vs observed separate, capture all cases including failure partials. Root source comparison uses same fixtures/args through registered tools; do not read captures. Capture native tool metadata and normal next requests. None policy force EACH glob/grep separately: neither declared/executed, no result/content leak; next text works.

Initialize owned fixture git repo per annex; snapshot after setup, verify unchanged. Never delete project before root original comparison. All19 invocations required; no framework/matrix expansion. Root runs runtime/original/checks/review. No real keys/.env/external model calls.

## SEARCH06 failure-path clarification (v1.0.2 unchanged)

No production/ownership/scenario changes. Tester-owned corrections only: operation
finally paths retain available frames/replies/provider windows/timings/partial streams
and actual failure stage. History not received is explicitly unavailable, never
reconstructed from expected/stale data. Persist before propagation without masking
original failure. Independently attempt agent close/fallback/reap, every pipe closure
and reader join, then remaining agents/provider cleanup even when an earlier stage
fails. Record all results/errors under bounded waits; expired deadline or fallback
cannot count as successful natural close. Statically trace operation-exception and
cleanup-exception paths. Small corrections to existing boundaries; no new harness,
new cases or fault injection. All19 calls/expectations/comparison criteria unchanged.
