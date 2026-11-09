# Native Instructions — public tester brief v1.1

Independently qualify NI01–08 against rust-native-instructions-public-contract.md
v1.1 (complete public appendix). Plan first. Own only NEW
rust/e2e/test_native_instructions.py and fixtures/native-instructions/**.

NI01: valid/default/invalid flags, explicit logical requirement, v2 without explicit
config using owned XDG roots, off errors and managed-recovery mismatch. Old off
profiles preserve behavior. Use documented correlated JSONL/experimental HTTP/SSE.
NI02: entry CRUD, JSON types, replacement/no-op, sorting/isolation, removal/reinsertion,
exact262144-byte acceptance/262145 rejection and reopen. Infer effects from public
entries/events/history/actual provider requests; no SQL/private introspection.
NI03: hold attempt, mutate entry, retry then advance logical Step. Apply mutation
only next Step; require exact baseline/update/removal text and one frozen System
message per actual change; unchanged/retry/restart no duplicates. Initial baseline
separate from chronology; retain IDs/ordering.
NI04: appendix keys/order/hashes/literal renderings. Owned global plus nearest/farther
AGENTS, missing/removal/change, environment/date, entry order; short replacement and
long compact diff. Capture actual model requests/public event hashes.
NI05: unprivileged profile; ordinary read must fail on existing discoverable project
AGENTS. Initial input pending/no baseline/provider, blocked keys and error503. Restore
permissions, explicitly resume once. After initialization unavailable retains old source;
restored changed content emits real update once. Restore permissions during cleanup.
Execute equivalent pinned public baseline stimulus before parity claim. Fresh reopen
may reset discovery; don't assume disabled watchers noticed chmod. Global denial differs.
Privilege bypass is setup failure, not pass/skip; no fake source endpoint/private service.
NI06: canonical deltas/committed revisions, initial absent text, exact later System
messages; reopen no duplicate. Instructions revision is not V2 event cursor.
NI07/08: explicitly report pending compaction/fork/move/revert, producers/plugins,
physical mode and default activation. Don't declare whole Instructions/M3 accepted.

Use owned home/XDG/config/project roots, synthetic loopback providers, explicit gates
and bounded cleanup. Public reference SDK/HTTP operation profile is documented in
rust-m0f-public-contract.md v1.2; no production/private helper inspection or application
replacement. Coordinator supplies artifacts, owns runtime. Return plan before edits,
then hashes/static checks and actual sanitized public failures/results.

## Pinned public SDK execution operation clarification

The pinned Promise SDK exports no session.resume. Retry the original pending input:

```ts
await sdk.session.prompt({ sessionID, id: originalMessageID, text: originalText, resume: true })
await sdk.session.wait({ sessionID })
```

Use original ID/payload: admission remains the original input; scheduling must not add
a second input. Prompt acknowledges admission/scheduling, not joined execution success;
wait observes idle independently of outcome. Before restoration require original admitted
item still in public inbox, no visible user message/provider request, and attempted
execution settled; retain actual public error/event observations. After restoration and
same-ID prompt require delivery/execution exactly once with no duplicate inbox/message.
Do not assert native INSTRUCTIONS_UNAVAILABLE/503 against pinned SDK; native mapping is
proposed interface only. The real baseline stimulus must establish the reference
expectation rather than assuming it.

For explicitly steered work only, public session.interrupt({sessionID,resume:true})
followed by session.wait schedules eligible retained steering; it does not resume queued
prompts. At idle interrupted:false does not mean no resume scheduled. Prefer same-ID
prompt for this baseline fixture. Fresh discovery initialization/reopen after permission
change is valid; do not assume disabled watchers noticed chmod.

Public bootstrap/SDK operation details are in the normative public contract section
"Pinned SDK bootstrap and public operations"; use that profile without private helpers.
