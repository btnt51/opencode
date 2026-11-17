# M4.07.c2 public tester brief v1.0.2

SHELLPERM01–06: parsed shell resources, pre-launch decisions, availability/errors, saved choices/restart, temporary external guards and20-call corpus in rust-native-shell-permission-public-corpus.json.

Author runnable stdlib unittest; plan FIRST and await GO. Execute AST/static only. Own ONLY /home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e/tests/native-shell-permission/test_shell_permission.py. Import/call approved Agent through specs/rust-native-jsonl-agent-api.md only; never inspect helper/production/source/diffs/other tests/private captures/DB or use introspection. Public permission operations and provider framing in specs/rust-native-permission-test-operation.md, supplemented by shell-permission-test-operation.md. Root runs all applications.

Absolute inputs ROOT_SHELL_PERMISSION_RUST_BIN, ROOT_SHELL_PERMISSION_BUN, ROOT_SHELL_PERMISSION_HOST, ROOT_SHELL_PERMISSION_PROJECT_DIR, ROOT_SHELL_PERMISSION_ARTIFACT_DIR, ROOT_SHELL_PERMISSION_EXTERNAL_DIR.

Launch RUST_BIN agent --db FRESH_DB --directory PROJECT --base-url LOCAL_PROVIDER/v1 --model local-shell-permission --bun BUN --host HOST --step-accounting logical --restart-recovery managed --tool-policy shell --permission-config ABS_CONFIG --max-active-sessions 2 --max-steps 4 --timeout-ms 5000. Config {projectID,agentRules}; trusted regression omits flag. Pool compatible Agents, fresh Sessions except declared repeat/restart. Same DB/project/model/baseURL/config across restart, provider remains alive, awaitIdle before independent fresh admission.

Provider emits exact declared shell call then SHELL_DONE for correlated result; fresh newest user markers return NEXT_DONE before old tool history matching. Wait for current provider request before checking advertisement. Use asynchronous session.prompt resume:true. Before approval require no child tool.started.pid/output/filesystem effect/ordinary continuation.

Successful Native result JSON content remains {stdout,stderr,exit:0,signal:null,timedOut:false,cancelled:false,truncated:false}. Original combines streams; Root compares declared bytes/exit/effects, not identical success envelopes. Cases7/11/12 Git stdout one git version line; Root compares same installed Git exactly.

Permission controls2s; ordinary Session operations including interrupt/awaitIdle15s. Settlement polls share one absolute15s from relevant ACK, no2s cap or reset. READY70s; natural close10s with ok reply, exit0, no fallback/errors, all cleanup flags true.

Persist literal manifest before execution, actual controller/events/history/provider observations before assertions, fixture snapshots and partial failures in finally. Independently close Agents/provider/pipes/readers and record outcomes/DB removal. No deleting persistent project fixtures; Root resets markers between Native and Original. Root owns18 Original calls and HTTP/SSE, two guards Native-only. No external model/credential access. Shared workspace role restrictions are not OS source isolation.


## Amendment v1.0.1 — legacy unsupported-profile regression

SHELLPERM01 intentionally supports logical shell+permission-config. Preserve
the legacy negative startup guard using logical echo-once+permission-config,
which remains unsupported and must reject before READY. No production change.
A separately assigned tester may read/edit ONLY the obsolete startup profile
literal and matching manifest expectations in
rust/e2e/tests/native-permission/test_permission.py. Preserve every other
PERM01 assertion and the entire17-flow corpus; do not remove/weaken the guard.
Root runs the full file-permission suite in addition to c2 checks. Tester static
only. The new20-call c2 corpus and public behavior are unchanged.


## Amendment v1.0.2 — configured running cancellation evidence

Case16 approval ACK does not imply child launch. Wait for current call's
tool.started.pid AND tool.output stdout READY\n before interrupting.
Configured cancellation emits tool.aborted, not ordinary tool.completed.
Retained subprocess result is tool.aborted.output and correlated durable
tool row output. Require cancelled:true, preserve actual stdout/stderr and
exit/signal/timedOut/truncated facts. Durable row has status:"aborted",
isError:true, structured interruption error and exact canonical content:
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
No ordinary continuation. Keep owned descendant cleanup, no LATE marker and
fresh same-process NEXT_DONE. Do not parse cancellation output from model content.
Supersedes only case16's ambiguous result-encoding wording; trusted no-config
encoding, pipes and all20 calls unchanged. No production workaround required.
