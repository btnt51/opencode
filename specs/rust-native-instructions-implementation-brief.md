# Native Instructions — implementation brief v1.1

Implement NI01–08 under rust-native-instructions-public-contract.md v1.1. First
staged opt-in deliverable only; full Instructions/M3/default parity stays open.

NI01: exact flags, explicit logical mode, default/override config resolution, off
errors and recovery compatibility. Historical missing fields mean off. Keep actual
JSONL/experimental HTTP transports and all old profiles.
NI02: Session-owned entries/canonical blobs/initial+current maps/epoch/revision,
atomic observed deltas+history. No redundant tombstone requirement. Retain referenced
blobs and removal provenance across restart.
NI03: observe before initial delivery and logical Step boundaries; baseline separate
from chronology; attempts/retries reload committed state without mid-Step observation.
Preserve exact frozen updates/removals/order/identity and restart idempotence.
NI04: exact public source keys/order, canonical ECMAScript JSON/hash, environment/date,
real global/upward discovery and diff-versus-replacement rendering. No fake sources.
NI05: initial unavailable leaves input pending/no baseline/attempt; later unavailable
retains prior values. Public blocked event/native error. Actual unprivileged pinned
baseline stimulus is prerequisite to runtime-equivalence claim, not an assumed pass.
NI06: exact entry commands, updated/blocked events, native System history/lowering;
Instructions revision is not a V2 cursor.
NI07: preserve ownership needed by later compaction/fork/move/revert; don't represent
pending integrations or producers/plugins/physical/default activation as accepted.
NI08: public black-box cases, restart/retry/cancellation and negative config/storage
checks, format/offline locked checks, retained regressions and independent review.

Production ownership ONLY new rust/cli/src/instructions.rs, optional
rust/cli/src/agent/instructions.rs; narrow integration in lib.rs, agent.rs,
agent/execution.rs, agent/logical.rs, serve.rs; narrowly required pinned Cargo
manifest/lock changes. No M0F/existing tests/frozen-input edits. Tester owns new
rust/e2e/test_native_instructions.py and fixtures/native-instructions/**.

No production writes before coordinator acceptance/current gates. Record exact
commands/artifact identities/results. Preserve other work; don't overwrite accepted
4ff release binary or historic a24 artifacts. Root coordinates runtime/build targets.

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
