# M0E public contract v1.2

Normative companion to paired M0E01–07 briefs. This is partial R3 admission
baseline qualification, not full M0/M2, runtime equivalence or performance closure.

## CLI

```text
bun --no-env-file rust/tools/run-session-corpus.ts --describe
bun --no-env-file rust/tools/run-session-corpus.ts --target baseline|rust|compare --baseline-root ABS --bun ABS [--rust-bin ABS --host ABS] [--case ID] [--output ABS]
```

Describe is exclusive, needs no artifacts, exits0. Run requires target, baseline
root and Bun; no defaults. Rust/compare require both Rust bin/host; baseline rejects
either. Case selects one exact ID below; omission selects all in listed order.
All path arguments absolute; inputs must exist/be usable. Unknown/duplicate flags,
missing values/required flags, invalid target/case, relative/conflicting flags or
positionals: exit2, empty stdout, one sanitized error: USAGE: line.

Missing/unusable absolute inputs: exit1, empty stdout, error: INPUT_UNAVAILABLE:.
Identity/import rejection or initial bootstrap failure before verified readiness:
exit1, empty stdout, appropriate category below. Every no-report failure preserves
existing output. No dependency installation or fallback baseline.

Once identity/actual imports verified and selected runtimes ready, execute cases.
Exit0 all clauses pass; exit1 any failure/global cleanup error; exit3 blocked with
no failure. Stdout exactly one newline-terminated JSON report, no logs. Complete
serialization and requested atomic publication BEFORE stdout. Sibling temp file
then atomic rename; file exactly stdout bytes. Publication failure exits1/empty
stdout/error: OUTPUT_PUBLICATION:, preserves old output/removes owned temp.

Preflight categories (error: CATEGORY: sanitized explanation plus newline):
BASELINE_DIRTY tracked production/runtime/config differs; BASELINE_EXTRA_RUNTIME
additional prohibited production/runtime inputs; BASELINE_IMPORT_ESCAPE actual
transitive workspace alias/symlink outside root; BASELINE_IDENTITY pin/tree/evidence
unverifiable; BOOTSTRAP_FAILED executable/runtime readiness failure. No private
excerpts/traces/credentials. Prepared variants isolate one category; multiple
coexisting defects permit any applicable category.

## Execution profiles (v1.2 clarification)

C01–C09 use the pinned local default retention profile: events.persist is omitted.
C10 uses the public server option events:{persist:true} BEFORE Session creation
and admission, and the same retention-enabled profile on every reopen of its
isolated durable state. Use the actual assembled HTTP server, without source
changes or replacement business logic.

Each baseline lifecycle start/reopen operation records sanitized actual constructor
options in request.options. C10 records request.options.events.persist:true;
default-profile operations omit events.persist. Redact credentials only. This
specifies the existing arbitrary request object, without new top-level report
fields or CLI flags.

Default local retention can advance the watermark without retaining replayable
payloads. Marker-only default reads are not retained-replay qualification. C10
qualifies only its declared retention-enabled profile, preserving all enqueue,
ordering, sync, exclusive-cursor and reopen requirements. Initial/reopen cursors
must match; explicit after=0 is allowed. All five Rust C10 clauses remain blocked
UNSUPPORTED_SESSION_LOG. The ten-case/34-clause scope and all other rules remain.

## Actual execution and mapping

Verify source against 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. All modes use
isolated execution/import probing; Rust-only verifies actual baseline modules but
makes no baseline Session admissions. Actual loaded workspace production paths/
hashes, not static declarations alone, establish provenance. Transitive workspace
imports must stay under verified baseline root. No discovery/external calls.

Create unique per-case Sessions and msg_ inputs, same logical IDs across targets.
Baseline prompt/synthetic and Rust prompt explicitly resume:false. Rust enqueue
OMITS resume because queue admission is intrinsically admit-only and rejects it.
Create Sessions before admissions. Use isolated temp durable state; reuse only for
reopen scenarios. 75-second operation/start deadlines; timeout fails and stops
owned process trees. No SQL inspection/model execution/plugins/external requests.

Baseline real authenticated HTTP: POST /api/session with explicit id/directory;
prompt/synthetic POST under /api/session/{sessionID}; GET /inbox; DELETE/PATCH
/inbox/{id}; GET /message?type=user and ?type=synthetic; GET
/api/experimental/session/{sessionID}/log?follow=false[&after=N]. JSON data envelope;
admission/list200, mutation204, conflict409. No visible inputs means both filtered
message lists empty.

Rust real agent launch: --db ABS --directory ABS --base-url http://127.0.0.1:1
--model m0e-unused --bun ABS --host ABS. Ready m2a/2. Unique request IDs;
session.create{sessionID}; session.prompt{sessionID,itemID,text,resume:false};
session.enqueue{sessionID,itemID,text}; session.inbox.list{sessionID};
session.inbox.update{sessionID,itemID,delivery:queue};
session.inbox.cancel{sessionID,itemID}; session.history{sessionID}; close. Omitted delivery maps prompt; queue maps enqueue.
Never steer/wake/drain. Retain raw native errors; public conflict maps semantic
conflict only for valid corresponding conflict scenario.

Baseline inbox comparison preserves returned order and id/sessionID/type/payload/
delivery, retaining created timestamp raw. Rust itemID->id, text->payload.text,
implicit user type/enclosing Session, actual returned delivery. Never sort inbox.
Only normalize generated timestamps/IDs when not explicit fixture identities;
never payload/meta/description/delivery/order/error/conflict/no-op/durability/replay.

## Immutable cases and clauses

Every clause checks baseline. R means Rust executable; otherwise blocked with
stated reason. Exact clause ID = case ID plus suffix, e.g. C01-user-first.text.
Expectations apply universally; mapping never changes baseline semantics.

| Case | Suffixes and expectation | Rust |
| --- | --- | --- |
| C01-user-first | .text first A=first, retry replacement retains first and one pending; .identity both acknowledgements identify same original ID, unique list entry | both R |
| C02-user-options | .metadata first {tag:first,nested:{n:1}}, retry {tag:second}, first object retained; .delivery first queue/retry omitted remains queue; .text first/replacement retains first | metadata blocked UNSUPPORTED_USER_METADATA; delivery/text R |
| C03-synthetic-first | .text/.description/.metadata/.delivery/.identity: first first/first description/{tag:first}/queue, retry replacement/second description/{tag:second}/steer; all originals and unique ID retained | all blocked UNSUPPORTED_SYNTHETIC |
| C04-cross-session | .user same ID in A then B conflicts, A unchanged/B empty; .synthetic identical synthetic scenario | user R; synthetic blocked UNSUPPORTED_SYNTHETIC |
| C05-cross-type | .user-synthetic user then same-ID synthetic conflicts; .synthetic-user reverse conflicts; original unique/unchanged | both blocked UNSUPPORTED_SYNTHETIC |
| C06-cancel-batch | .order queue A/B/C texts a/b/c; .middle cancel B leaves A/C; .repeat cancel B again succeeds/no changes; .missing cancel never-admitted D succeeds/no changes | all R; supported missing-cancel mismatch FAILS |
| C07-delivery-default | .default omitted=steer; .queue explicit=queue; .pending admission order retained; .invisible no visible user/synthetic messages | all R |
| C08-requeue | omitted A=a, queue B=b, change A to queue; .delivery both queue; .identity same A/B; .payload same texts; .order A/B retained | all R |
| C09-reopen | separate fresh stores: .graceful acknowledged queue survives close/reopen ID/text/delivery; .sigkill acknowledged queue survives SIGKILL/reopen; .invisible both expose no visible user/synthetic | all R; unavailable SIGKILL platform blocks only .sigkill UNSUPPORTED_SIGKILL_PLATFORM |
| C10-log-replay | queue A; .enqueued durable session.inbox.enqueued for A; .ordered nonnegative integer sequences strictly increasing, gaps legal; .synced exactly one log.synced matching aggregate/integer watermark>=last sequence; .exclusive after observed seq returns exactly greater durable events plus valid marker; .reopen same durable events/IDs/sequences/watermark | all blocked UNSUPPORTED_SESSION_LOG |

## Description and report

JSON values only. Describe schema (cases/clauses in table order; expectation strings
state exact corresponding assertions/concrete values):

```text
{schema_version:1,task:"M0E",requirements:["M0E01","M0E02","M0E03","M0E04","M0E05","M0E06","M0E07"],baseline_commit:string,cases:[{id:string,clauses:[{id:string,expectation:string,baseline:"execute",rust:{status:"execute"|"blocked",reason:string|null}}]}],exit_codes:{pass:0,fail:1,blocked:3}}
```

Report:

```text
{schema_version:1,task:"M0E",target:"baseline"|"rust"|"compare",baseline_commit:string,status:"pass"|"fail"|"blocked",provenance,operations,cases,summary,cleanup,limitations:string[],errors:string[]}
```

provenance ALWAYS verified/non-null:
{baseline_root:string,baseline_root_explicit:true,baseline_tree_sha:string,
source_identity:verified_pinned_workspace,
workspace_imports:[{path:string,realpath:string,sha256:string}],
bun:{path,version,sha256},rust:{path,sha256}|null,host:{path,sha256}|null}.
Paths canonical absolute; lower SHA256 except Git tree ID. Actual loaded workspace
modules unique/sorted canonical path, under selected root. Identity rejection
emits no report, never fake verified provenance.

operations ordered {index,case_id,target:baseline|rust,kind:http|jsonl|lifecycle,
request:object,response:object|null}. HTTP method/path/body/status/body; log body
includes parsed frames and original SSE text. Lifecycle start/close/SIGKILL/reopen
records acknowledgement ordering. Redact only credentials.

cases [{id,status,clauses:[{id,status,reason:string|null,baseline:observation|null,
rust:observation|null}]}]; observation={raw_operation_indexes:number[],normalized:JSON}.
Blocked side null. Baseline-only leaves rust null without blocking. Rust-only
verifies baseline but executes no baseline Session operations. Compare also checks
normalized supported observations. Silently ignored unsupported fields remain
blocked, not pass.

summary={cases:{total,pass,fail,blocked},clauses:{total,pass,fail,blocked}} integer
counts, each selected clause once. Within clause/case fail>blocked>pass. Failure
assertions do not automatically abort independently observable checks. On case
operational failure retain completed results/real observations; first affected
executable clause fail OPERATION_ERROR, later unexecuted executable clauses fail
CASE_ABORTED; unsupported clauses keep their blocked reason. Missing observation
null, preserve other target observations; failed attempted operation response:null
if no reply. Add sanitized case-qualified errors, never fabricate operations.
Continue subsequent cases fresh; startup-failed case first executable clause fails
OPERATION_ERROR, remaining executable fail CASE_ABORTED. Represent all selected
cases/clauses.

cleanup={workers_stopped:boolean,streams_closed:boolean,temp_removed:boolean}, all
true on ordinary completion including semantic failure/blocked. Run fail if any
case fails OR global cleanup error; else blocked if any case blocked, else pass.
Global cleanup adds CLEANUP_FAILED to errors/truthful flags/exit1 without changing
completed case/clause statuses/counts. Ordinary pass/blocked/semantic mismatch
stderr empty; per-case operational errors only sanitized category lines.

limitations must state partial R3 admission coverage and wider API/CLI/plugins/
media/execution/Instructions/compaction/controls/jobs/platform/performance open.
No speedup/performance threshold claims. No automatic dependency installation.

## Benchmark addition

Optional --baseline-root ABS; default current root remains strict. Other options,
exit conventions/report fields and four actual lanes unchanged. Add environment
baseline_tree_sha (pinned Git tree string) and baseline_root_explicit (boolean).
TS lanes import/launch only selected verified root; target artifacts remain
separately identified. Baseline Bun lock selected root, Cargo lock target root.
