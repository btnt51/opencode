# Public first admission wins verifier v1.1

Story 1-133 / M0.44.r04. Plan first. Own only `rust/e2e/tests/first-admission/run_scenario.py`. Read this brief, the public contract JSON at `specs/evidence/rust-m0r4-first-admission/cases.json`, and approved public helper `rust/e2e/tests/durable-delivery/run_scenario.py`. Executables and private sources opaque. Coordinator runs launcher. Runner flags exactly --binding --binary --owned-root --server-entrypoint; spawn [binary,"--no-env-file","run",entrypoint] cwd owned-root/workspace with owned inherited synthetic environment. Check hashes/lengths and Bun version. Read JSON stdout and host-scope.jsonl. Write result.json under owned root, with top-level cleanup.pid identifying reaped child. No HTTP listener.

Receipt schema {probe:"first-admission",pid,outcomes:[Case,Case],wakes:[{sessionID}],resumes:0}. Case {case,sessionID,id,caseIDs,first,pendingRetry,pendingBefore,pendingAfter,promoted,beforePurge,afterPurge,purgedEnqueues,deliveredRetry,deliveredAfter,publicMessages}. Snapshot {inbox:Row[],messages:Row[],events:Row[],watermark:Row[]}. Exact inputs/IDs are in public contract JSON; binding cases replicate them. Schema for rows and public time is the approved durable-delivery helper's demonstrated schema.

**FI01** Order user, synthetic. Identity fields and caseIDs exact. First return matches firstInput identity, type, delivery and text/metadata/description payload with numeric time.created.

**FI02** pendingRetry equals first. pending snapshots identical, one matching pending row, no messages, created/enqueued seq0/1, watermark1. Bind row, enqueue and first receipt payload/time.

**FI03** promoted=1. beforePurge no inbox, one original message and created/enqueued/delivered events seq0/1/2. Watermark2. Exact prefix and delivered data {sessionID,inboxID}. purgedEnqueues=1; afterPurge differs only by removal of own enqueue event. deliveredAfter exactly afterPurge. Delivered retry retains first identity/type/payload and returns requested retry mode. Retry time.created equals public message and delivered-event times. Final publicMessages exactly one first-valued message including original text/metadata and synthetic description. Compare bound row and public payload/identity/time. No re-enqueue/redelivery.

**FI04** wakes exactly [{sessionID:user},{sessionID:user},{sessionID:synthetic},{sessionID:synthetic}], resumes 0. Advisory wake is expected independent of durable mutation.

**FI05** Four explicit case IDs, first admission/pending/delivered only. Controlled history removal is fixture preparation.

**FI06** operation <=40 sec, disposal <=10 sec, outer <=65 sec. Natural exit0/reap, exact ordered before-app-disposal and after-app-disposal markers with same actual PID and UTC stamps. Retain observations, actual child exit info and first failure on any check. No restart, concurrency or parent/epic claim. Author runs syntax only.
