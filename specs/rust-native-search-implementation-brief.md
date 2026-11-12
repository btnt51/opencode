# M4.02 implementation brief v1.0.2

SEARCH01–06 implement integrated native glob/grep, covering the parent's fixed-project glob/text/order/exclusion/truncation criterion. Rust first → identical registered original tool calls → checks/review/commit. No reference-first campaign.

SEARCH01 integration: logical-only --tool-policy search and required absolute --search-binary PATH for that policy. Advertise BOTH glob and grep; preserve existing policies/defaults. Trusted-host read-only relative/absolute/owned-external access; no sandbox claim. Invoke supplied existing Rust ripgrep executable directly with argument vectors, never shell or TS. Pin executable bytes; root makes original resolve same binary via controlled PATH. No download/Cargo dependencies.

SEARCH02 schemas, results and model content: exact shared public annex normative. Default limit100; positive explicit limit; collect one extra result to determine truncation. Glob hides hidden unless requested and always excludes .git; grep includes hidden/excludes .git. Preserve original ignore semantics, including positive glob/include overrides.

SEARCH03 preserve encounter order; original requests no sort. Single-file matches ascending line order; complete cross-file results compare exact matching-row sets, actual order retained. Limited glob unique valid subset/exact count/notice; single-file grep exact truncated prefix. Match UTF-8 byte offsets/submatches and 2000-character previews in annex.

SEARCH04 recoverable errors for arguments, missing/not-directory path, invalid regex. Ignore unknown properties at execution while schemas disallow extras. Timeout30s and interruption terminate/reap owned rg and drain/close pipes; concurrently drain stderr with bounded retained diagnostics. No shell interpretation. Native exact codes/messages in annex; original errors compare same rejection class, not diagnostic bytes.

SEARCH05 read-style completion/history with correlated name/callID/content/output/isError plus metadata: glob {count:number,truncated:boolean}, grep {matches:number,truncated:boolean}. Success output is original array shape. Error output {type:'error',code,message}; content=message. Strip metadata/output/isError from provider messages. Persist matching content/call correlation; normal model continuation, no tool-error retry.

SEARCH06 finite19 invocations in annex; reused search agent/freshSession percase, separate none-policy agent/freshDB. After errors fresh NEXT_DONE sameSession/process. Read-only snapshots unchanged. Root supplies persistent owned /tmp fixture and repeats actual registered tools on original after Rust works.

Ownership ONLY rust/cli/src/agent.rs, rust/cli/src/agent/logical.rs, NEW rust/cli/src/agent/search.rs. Inspect pinned original B/packages/core/src/tool/plugin/{glob,grep}.ts and filesystem/search.ts/ripgrep.ts as necessary. No helpers/Cargo/bridge changes expected; ask before essential extra write paths. Tester owns ONLY rust/e2e/tests/native-search/test_search.py; do not read/edit it. Others work in workspace; preserve their edits.

Root runs full corpus, source comparison, affected read/shell/echo/none regressions, fmt/clippy/Cargo/canonicalBun, OS witnesses/docs/Git. M4.02 closes only after full declared corpus/checks/review. Platform/resource/security hardening stays crosscutting; no hostile-filesystem/non-UTF8-filename/full-permission claim.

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
