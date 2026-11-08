# M0E immutable Session admission — implementation brief v1.1

M0E01–07; normative [public contract v1.1](rust-m0e-public-contract.md).

M0E01: verify selected baseline against commit
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, retaining conservative tracked
production/config/lock and additional-runtime-input guards. Verify actual loaded
transitive workspace imports remain inside that root and match pinned files;
reject escaped aliases even when baseline bytes are clean. Resolve baseline
SDK/CLI/ServerFetch/Effect from selected root, never modified target code.

M0E02: optional absolute --baseline-root for benchmark; omission preserves strict
current-root behavior. Preserve existing validation/exit conventions/fields/four
real lanes. Add environment.baseline_tree_sha:string (pinned Git tree ID) and
baseline_root_explicit:boolean. Baseline Bun lock uses selected root; target Rust
Cargo lock/binary/host remain independent continuation artifacts.

M0E03: execute all public corpus cases through actual pinned assembled HTTP fetch
with persistent isolated temp SQLite. Reopen worker using same state. Rust uses
actual public agent JSONL. No SQL inspection, model/provider discovery, plugins,
external requests or application runtime changes. Admissions never run models.

M0E04: immutable shared cases/clauses and baseline expectations from contract;
no target-dependent baseline semantics or business-logic emulator.

M0E05: unsupported Rust clauses blocked individually, supported differences fail
(including cancellation). Never normalize away payload/meta/description/delivery/
order/conflicts/no-ops/durability/replay.

M0E06: exact CLI/description/report/aggregation/cleanup/atomic publication and
error categories. Reports have verified non-null provenance. Rust-only isolated
import probe establishes actual baseline modules without Session admissions.
Preflight failures emit no report; execute/publish phases follow annex boundaries.

M0E07: partial R3 admission baseline only, not full M0/M2/runtime/performance parity.

Technical evidence: pinned public HTTP supports prompt/synthetic/inbox/projected
message reads and durable log with durable.seq/log.synced; gaps legal. Existing
benchmark workers import relative to continuation root; legitimate M3D SDK edits
therefore fail its strict source guard. Preserve guard, select genuine baseline.

Production ownership: rust/tools/run-session-corpus.ts, rust/tools/session-corpus/**,
rust/tools/benchmark-baseline.ts, benchmark-sdk-worker.ts, benchmark-cli-worker.ts.
No application/generated clients/M3D/tests/dependencies/agent-setting edits.
Coordinator owns docs/CI/evidence; tester owns its dedicated tests and limited
retained M0B invocation adaptation. No production writes by tester.

Require all ten baseline cases, honest target outcomes, supplied opaque dirty/
extra/escape root rejection, four genuine benchmark lanes, output preservation,
cleanup, focused tests/tool typechecks, canonical Bun check and final review.
Do not qualify registry rows without exact scenario/report evidence. Wider API,
CLI/plugins/media/execution/Instructions/compaction/controls/jobs/platform/perf
remain open. Analyst read only. Begin only after coordinator contract acceptance.
