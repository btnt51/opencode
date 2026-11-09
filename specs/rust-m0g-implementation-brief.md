# Implementation brief v1.0 — M0G

Task M0G-execution-restart-baseline; requirements M0G01–06. Pin
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. This qualifies a reference
baseline corpus, not native Rust behavior or whole M0.

CLI:
```
bun --no-env-file rust/tools/run-execution-corpus.ts --describe
bun --no-env-file rust/tools/run-execution-corpus.ts --baseline-root ABS --bun ABS [--case G01|G02|G03] [--output ABS]
```
M0G01: exclusive describe prints a deterministic catalogue of the three cases
and ten clauses below, without execution/writes. Omitted case runs all in order.
Reject duplicate/unknown/conflicting/missing-value/positional arguments and relative
paths: exit2, empty stdout, sanitized stderr. Unusable inputs/provenance/bootstrap
failures: exit1, empty stdout. Completed reports exit0 only if all selected clauses
pass, otherwise1. Output compact JSON plus LF. Atomic requested file equals stdout;
publication failure preserves old output, removes temporaries and emits no stdout.

M0G02: verify actual loaded production files against pinned Git blobs, including
transitive workspace imports; reject dirty/extra/escaped inputs. Record Bun version,
hash and loaded path/blob/hash evidence. No dependency installation or fallback.

M0G03: actual public SDK, persistent isolated SQLite; events.persist:true,
models.fetch:false, fs.filewatcher:false, fs.fff:false, config.project:true,
compaction.auto:false. Owned stable loopback /v1 OpenAI HTTP Responses provider,
synthetic credential, fixture/fixture-model, tools/text capabilities,
context200000/output32000. Passive public observation plugin configured before
startup and reopen correlates Session/kind. Preserve auxiliary requests separately.
Public profile and evidence shapes: specs/rust-m0f-public-contract.md v1.2.

M0G04 catalogue:
- G01.admission: one original enqueue/delivery/user identity.
- G01.completion: one primary response, fixture answer and execution success.
- G01.reopen: completed history survives graceful reopen without new primary.
- G02.requests: gated first primary returns503 with x-should-retry:true;
  second returns fixture answer; exactly2 primary requests.
- G02.step: two step.started share generated assistantMessageID distinct from
  inputID; one step.ended; retry scheduled with attempt2/status503.
- G02.ordering: first start < retry scheduled < second start < ended < success.
- G03.kill: SIGKILL actual SDK owner after first primary reaches provider,
  before response headers/body; record actual exit status.
- G03.recovery: same database/profile reopens and completes automatically;
  exactly one synthetic metadata.notice=restart.
- G03.identity: original enqueue/delivery/user each occur once; inbox consumed.
- G03.terminal: another reopen preserves success without extra primary/notices.

M0G05 report fields: schema_version:1, task:"execution-restart-corpus",
baseline_commit, selected_cases, status:"pass"|"fail", provenance, operations,
clauses, cleanup, errors. Evidence field shapes follow public M0F v1.2 contract;
lane="sdk-http", requirement=M0G04. Selected clauses appear exactly once and
reference real operations. Preserve raw replies/provider bytes, durable IDs,
sequences and exits; do not substitute summaries or infer exactly-once effects.

M0G06: startup/operation75s; case300s plus bounded teardown. Close resources,
release gates, kill/reap owned process trees, remove owned state. Expected G03
SIGKILL is evidence; unexpected interruptions, aborted clauses or cleanup errors
fail truthfully. Continue independent cases when safe. No external providers or
user profiles. Independent suite, genuine full corpus, focused strict tool checks,
canonical root bun run check and final review are required.

Technical context: reuse established M0E/F provenance principles. Prior public
reference observations ni-reference-retry-r7 and ni-reference-boundaries-r3 inform
the profile; they do not replace qualification. SDK is actual OpenCode.create;
no business-logic replacement, private claims/SQL injection or Rust behavior edits.

Write ownership: ONLY new rust/tools/run-execution-corpus.ts and
rust/tools/execution-corpus/**. Existing infrastructure changes require revised
ownership approval from coordinator. Do not edit tests or briefs. You are not
alone: preserve others' edits. Existing Core/bridge and runtime inputs are frozen.
Tester owns dedicated e2e paths; coordinator owns specs/status.
