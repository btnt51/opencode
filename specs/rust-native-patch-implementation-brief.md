# M4.04 implementation brief v1.0.2

PATCH01–06 complete native patch deliverable. Rust first → identical independently reset original scenarios → checks/review/commit. Shared public corpus: rust-native-patch-public-corpus.md.

PATCH01 logical-only `--tool-policy patch`, advertising `patch {patchText:string}` with additionalProperties:false. Execution ignores excess properties. Native parser supports original Begin/End, Add/Delete/Update/Move, @@ context, EOF, environment header and heredoc. Port full original semantics, no TS patch executor or fixture transformations.

PATCH02 parse/prepare ALL hunks before mutations; failed reads/context leave all files unchanged. Repeated updates derive from previous prepared updates. Add may overwrite existing files with add semantics.

PATCH03 cooperating source/destination locks in consistent order through prepare/apply/format/result. Apply sequentially; later application failure retains earlier effects. Move writes destination before removing source; preserve partial failure behavior, no invented rollback.

PATCH04 reuse genuine formatter bridge; allow --formatter-config with patch. Format deduplicated non-delete applied targets only after all mutations succeed. True repairs required BOM. False uses pre-format text for reported diff even if failed formatter changed actual bytes: patch-specific source behavior. Diffs BOM-free; headers absolute original source path, file field final resource; source indentation trimming applies.

PATCH05 exact public output/content/metadata/history, errors and provider continuation. Error codes INVALID_ARGUMENTS shape, INVALID_PATCH syntax, EMPTY_PATCH, PREPARATION_FAILED, APPLY_FAILED. Preserve source-compatible stable error messages/phase/failed resource/completed-resource suffix; OS detail may differ and is retained, not silently equated. No retry/crash-idempotency claim.

PATCH06 twenty-one Native calls, twenty registered Original comparisons and native-only none guard. Pooled patch agent/fresh sessions; separate none DB WITHOUT formatter flag. Same-session NEXT_DONE after errors. Explicit trusted owned fixtures. Patch config only .fmt upper/.partial map, inherited FMT_LOG/FMT_VALUE. Model gpt-native-patch in BOTH; original hides patch for ordinary model names.

Production ownership ONLY rust/cli/src/agent.rs, agent/logical.rs, NEW agent/patch.rs, agent/write.rs solely sharing native path/BOM/diff/transaction helpers without altering accepted semantics. No bridge/Cargo/dependency changes expected. Original B=/home/btnt51/ai/opencode/rust/target/v2-baseline commit3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a: packages/util/src/patch.ts and packages/core/src/tool/plugin/patch.ts, file-diff.ts. Current C=/home/btnt51/ai/opencode/rust/target/continuation-worktree HEAD0bbf965e2a.

Tester owns ONLY rust/e2e/tests/native-patch/test_patch.py; AST only, root runs apps. Root owns original operator/evidence/regressions/docs/Git. Required full corpus, retained write/formatter and affected policy regressions, fmt/clippy/Cargo/bridge typecheck/canonical Bun, metadata/cleanup audit and review. No broad config discovery, permissions UI, snapshots/LSP or hostile-filesystem guarantees. Other workers present: preserve their edits and protected unrelated fixtures. Writers must not edit tests/briefs/settings.


Public execution details (same v1.0.2 contract): [local fixture operation](rust-native-patch-test-operation.md). Tester authors runnable Agent tests; only root executes applications.


PATCH06 clarification v1.0.2 (unchanged contract): runnable21 required; AST-only limits tester execution. Recoverable patch errors persist correlated tool errors and continue PATCH_DONE then fresh NEXT_DONE. Case19 none PROVIDER_PROTOCOL is execution rejection: no tool completion/durable tool result/leaked content; NEXT_DONE has no invented tool result. Capture filesystem/log/result/history/frames independently and immediately, retaining unavailable facts without masking the first failure. Independently attempt and record actual Agent, provider/thread, environment and owned DB cleanup; earlier errors never skip later outcomes.


PATCH01/PATCH04 amendment v1.0.2: existing shared normalization already matches Original; reuse it, no duplicate helper or production change unless runtime demonstrates mismatch. Post-apply reread includes deduplicated non-delete applied targets even if later removed; absence is APPLY_FAILED after mutation, preserving effects/completed suffix. Add exactly public cases20/21:21 Native/20 paired total, case19 remains native-only. Preserve correlated completions independently of resume success, including finally recovery from the current public event window.
