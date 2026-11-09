# M0F runner public contract v1.3

This companion amends new instructions-corpus executions only. Historical
rust-m0f-public-contract.md v1.2 and its accepted artifacts remain unchanged.
Apply v1.2 except for M0F03.runner-gap and resulting aggregation. Preserve
M0F01–08, seven cases,30 clause IDs/order/lanes, CLI flags, top-level schema,
other clause semantics and M0F08 strict loaded-source provenance.

Describe replaces only the runner clause expectation with:
`project permission denial blocks initial delivery; same-item recovery once`.
The clause remains sdk-http. No private services, SQL, baseline modification,
global instruction permission changes, UID impersonation or elevation.

## Permission control

Supported profile: Linux, nonzero effective UID, effective file denial under
the same worker identity that executes the SDK. Before SDK creation write/read
and hash the owned file, chmod000 and actually attempt another read. Only
EACCES/EPERM establishes denial. Keep its directory accessible.

Public fixture data: the owned project AGENTS.md contains exactly the UTF-8
bytes of "M0F03 runner permission fixture.\n" (no BOM). Permissions change;
content remains identical before denial and after restoration. Both readable
and restoration SHA256 values equal the hash of those declared bytes. Recovered
primary context system text and correlated primary wire instructions contain
the exact marker "M0F03 runner permission fixture.". This does not depend on
path wrappers or trailing-newline rendering.

Record the existing operation envelope as:
```ts
{
  id, case_id: "M0F03", lane: "sdk-http", ordinal, kind: "lifecycle",
  request: { operation: "project-permission-control" },
  response: {
    platform: string, euid: number | null, path: string,
    readable: null | { mode: number, sha256: string },
    denied: null | { mode: number, read_error: string | null },
    supported: boolean,
    unsupported_reason: null | "PLATFORM" | "IDENTITY" |
      "CHMOD_UNAVAILABLE" | "DENIAL_INEFFECTIVE"
  },
  raw: { request: null, response: null }, error: null
}
```
Path is absolute owned project/AGENTS.md; mode fields contain permission bits.
Supported evidence has readable SHA256, denied mode0/EACCES or EPERM, true
supported and null unsupported reason. Unsupported controls retain completed
observations; never fabricate missing stages. Unexpected filesystem errors are
operational failures, not unsupported capability.

## Blocked phase and recovery

Reuse existing v1.2 SDK/provider options, isolated discovery, passive hooks and
wire capture. Public operations are:
```ts
sdk.session.create({ id, location: { directory }, model: { providerID, id } })
sdk.session.prompt({ sessionID, id: messageID, text })
sdk.session.wait({ sessionID })
sdk.session.inbox.list({ sessionID })
sdk.message.list({ sessionID, type: "user", order: "asc" })
sdk.session.context({ sessionID })
sdk.session.log({ sessionID, follow: false }) // async iterable
```
Retain existing SDK request {method,input} and actual unwrapped response; wait
success is null. Preserve existing event operations/public envelopes.

After initial wait, prompt/wait resolved; one original enqueue, original item
pending, no visible user/delivery/installed instruction baseline and no model,
HTTP or provider requests. Durable log contains execution failure:
```json
{"type":"unknown","message":"Instruction initialization blocked by unavailable sources: core/instructions"}
```
Restore0644 and read/hash unchanged bytes. Record lifecycle operation:
```ts
{
  /* existing envelope */
  request: { operation: "project-permission-restore" },
  response: { path: string, mode: 420, sha256: string, restored: true }
}
```
Restoration errors retain observed values, null unavailable values,
restored:false and operational error. Always attempt restoration during cleanup.

Await sdk.close(), reopen identical options/database/provider endpoint, then:
```ts
sdk.session.prompt({ sessionID, id: messageID, text, resume: true })
sdk.session.wait({ sessionID })
```
There is no separate resume API. Require one original enqueue/delivery/user,
empty inbox and successful execution. Initial session.instructions.updated has
hexadecimal core/instructions hash without chronological text. Restored project
instructions occur in passive primary context and actual primary wire
instructions. Exactly one primary and one separately classified title request;
correlate each HTTP hook and wire request exactly once.

Both phases record:
```ts
{
  /* existing envelope; kind lifecycle, lane sdk-http */
  request: {
    operation: "runner-phase", phase: "blocked" | "recovered",
    sessionID: string, messageID: string
  },
  response: {
    settled: true,
    operation_ids: {
      prompt: string, wait: string, inbox: string, messages: string,
      context: string, events: string[], context_hooks: string[],
      model_hooks: string[], http_hooks: string[], provider: string[]
    }
  },
  raw: { request: null, response: null }, error: null
}
```
References identify preceding actual same-case operations. Blocked
context_hooks/model_hooks/http_hooks/provider arrays are empty; events references
remain populated with blocked-phase facts. Recovered request/hook arrays contain
recovery-phase observations only; its log may replay earlier durable facts.
Deduplicate by event ID and order by sequence. Include all relevant operations,
not favorable subsets. Do not substitute computed counts for raw evidence.

The clause references controls, restoration, reopen and both phases plus their
underlying evidence. Supported success passes with null reason. Unsupported
controls yield required unproven, reason PROJECT_PERMISSION_DENIAL_UNSUPPORTED,
with actual control references. Once real denial is established wrong behavior
fails; operational/cleanup failures remain errors. Do not await provider arrival
in the blocked phase.

Supported full success:30PASS/0FAIL/0UNPROVEN,exit0; selected03:6PASS,exit0.
Unsupported failure-free full:29PASS/1UNPROVEN,exit3; selected03:
5PASS/1UNPROVEN,exit3. Preserve failure precedence, atomic publication, strict
provenance, truthful cleanup and deadlines. Native Instructions/full M0/M3
remain open.

## Public SDK type clarification — ratified v1.3

Preserve actual response shapes: session.inbox.list returns an array;
session.context returns an array; message.list returns
{data:[...],cursor:{previous:string|null,next:string|null}}. Original user counts
come from message.list response.data. Blocked inbox contains original pending
item; blocked user page is {data:[],cursor:{previous:null,next:null}}. Blocked
context may contain execution-status information: require absence of the original
user, not an empty context. Recovered page.data contains exactly one original
{id,text,type:"user",time:{created:...}}.

Blocked failure event is session.execution.failed with
data:{sessionID,error:{type:"unknown",message:"Instruction initialization blocked by unavailable sources: core/instructions"}}.
Recovery terminates with session.execution.succeeded, not
session.execution.completed. Preserve event envelopes/sequences; log.synced is
the replay marker. This clarifies existing public types without schema/scope or
requirement changes.

## Public event and correlation clarification — ratified v1.3

log.synced has {type,aggregateID,seq}, without event id or durable. Retain its
operation reference; deduplicate/order only durable Session facts by event ID
and durable.seq.

Context hooks have no kind. Correlate recovered primary context by Session,
agent, model and causal order with primary model/HTTP hooks and wire evidence.
Preserve hook and wire headers separately: wire may add transport headers.
Require unique correlation using Session/model/kind where exposed, method, URL,
body, matching shared client headers and causal order, not whole-object equality.

The clause references the SDK reopen after permission restoration and before
the same-item recovery prompt. Other opens remain recorded but need not all
appear in clause references.

Identify the original item structurally: prompt input id, inbox item id, user
message id and enqueue/delivery event data.inboxID. Phase references exhaustively
include relevant underlying operations, including replay markers, without
requiring marker event IDs or selecting favorable subsets.

The supported-host positive permission-denial/recovery gate remains mandatory.
Add conditional unsupported aggregation checks whenever genuine unsupported
controls are observed. Do not fabricate unsupported controls or substitute that
branch for positive qualification. Report unsupported-profile behavior as
dynamically untested without a genuine unsupported run.

## Phase-local replay markers and unsupported aggregation — ratified v1.3

Validate log.synced separately from durable Session facts; durable collections
exclude markers. Each phase references all same-Session durable facts through
that phase's read cursor, plus its own replay marker(s). Recovered phases may
reuse earlier durable-operation references but need not reference an earlier
phase's marker. Determine completeness using durable.seq <= phaseMarker.seq,
event-ID deduplication and sequence order. Markers require operation references,
not event IDs.

When genuine external controls yield unsupported capability, assert actual
control references, PROJECT_PERMISSION_DENIAL_UNSUPPORTED and failure-free
aggregation: selected03 fivePASS/oneUNPROVEN; full29PASS/oneUNPROVEN;exit3.
Current supported-host qualification requires sixPASS/30PASS respectively,exit0.
Do not fabricate unsupported runs; mark that dynamic profile untested when no
genuine control/run exists.

## CLI exit selection — ratified v1.3

Standalone --describe always exits0, independent of capability. Select run status
from genuine external controls before asserting it: supported6/30PASS,exit0;
unsupported5/1 or29/1,exit3 with required reason/control references. Preserve
prior CLI/negative checks and mandatory current supported-host qualification.
