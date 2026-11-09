# Native Instructions — public contract v1.4

NI01–08 define the first native Instructions deliverable. This is a staged opt-in;
full parity/default activation remain mandatory. No whole Instructions/M3 acceptance.

## NI01: activation and API

--instructions off|v2 defaults off. --instruction-config ABS is optional for v2,
invalid with off. v2 requires explicit --step-accounting logical. Unknown/duplicate
flags, missing values, invalid mode, relative explicit configuration path or
unusable explicit directory fail exit2 before readiness/provider access.
Without override use XDG_CONFIG_HOME/opencode, otherwise normal OS home's
.config/opencode; create the default directory on initialization. OPENCODE_TEST_HOME
controls discovery home when present, otherwise use normal OS home. Tests own all
home/XDG/config/project roots before startup.

Off preserves existing execution and stored data. On a valid known Session,
instruction commands while off return INVALID_REQUEST/400; invalid Session identity
INVALID_REQUEST; unknown Session NOT_FOUND/404. Other unknown commands unchanged.
Recovery compares instruction mode and resolved configuration path. Changed effective
profile with outstanding claims fails RECOVERY_CONFIG_MISMATCH before readiness or
provider access. Historical missing profile fields mean off.

Public JSONL/experimental HTTP commands:
- session.instructions.entry.list {sessionID} => ordered [{key,value}].
- session.instructions.entry.put {sessionID,key,value} => null.
- session.instructions.entry.remove {sessionID,key} => null.

Use existing correlated envelopes. Keys match ^[a-z0-9][a-z0-9._-]*$; any JSON value.
Compact serialized value262144 UTF-8 bytes succeeds;262145 fails atomically.
Invalid input INVALID_REQUEST/400; unknown Session NOT_FOUND/404; oversized value
LIMIT_EXCEEDED/413. Deleting absent entry is a no-op. Preserve sorting, replacement,
reinsertion, Session isolation and reopen.

## NI02/03: durable state and boundaries

Session owns entries, content-addressed blobs, initial/current maps, epoch/revision.
Commit observed deltas and frozen history atomically. Mutation alone neither advances
observed state nor adds history. A removal remains observable across restart until
applied. No tombstone representation is prescribed; prior current state plus inventory
may supply removal provenance. Keep blobs referenced by epoch/current state available.

Initial preparation observes before inbox delivery. Subsequent provider-attempt
preparation refreshes sources and committed context, including retries and recovery.
Initial observation establishes an epoch baseline without chronological System text.
Later changes/removals freeze exact rendered text once in ordered history. Unchanged
observations emit nothing; already-issued requests retain their prepared context.
Persist maps/blobs/revisions across restart; do not confuse native durable counters
with restoration of the pinned reference runner's transient preparation.

## NI04: sources, canonical hashes and discovery

Supported source order: core/environment, core/date, core/instructions, then api/K
entries sorted by key. Additional producers remain pending, not fake empty sources.
Hash source JSON value, not rendered text: ECMAScript JSON string escaping/number
serialization; object keys recursively sorted lexicographically by UTF-16 code units,
including numeric-looking keys; arrays retain order; no string/Unicode normalization.
Canonical JSON has no extra whitespace; hash UTF-8 bytes with SHA-256, lowercase64hex.
core/instructions is ordered [{path,content}] with resolved absolute paths; API entries
retain JSON values.

Resolve launch directory, home and project root. Project root is nearest enclosing
recognized Git/Mercurial root; without repository it is launch directory. Global file
is instruction-config/AGENTS.md. Walk launch directory upward inclusively: if launch is
inside home stop at home, otherwise at project root. Include existing AGENTS.md nearest
to farthest. Global comes first; deduplicate at first position if encountered again.
Missing means absence; preserve exact file contents/trailing LF. Rescan execution
boundaries; no watcher timing required in native profile.

Environment source value (substitute actual values; Node-compatible platform names):

```text
<env>
  Current conversation session ID: SESSION
  Working directory: DIRECTORY
  Workspace root folder: PROJECT_ROOT
  Is directory a git repo: yes|no
  Platform: PLATFORM
  Prefer TMP over generic system temporary directories such as /tmp; it is pre-created and approved for external access.
</env>
```

TMP is resolved application temporary directory, OS-temp/opencode, created before use.
Initial environment prefix: Here is some useful information about the environment you are running in:
Changed prefix: The environment you are running in is now:
Follow prefix with LF and environment block. Date source is local Date.toDateString(),
e.g. Mon Nov 09 2026. Initial: Today's date: DATE. Changed: Today's date is now: DATE.

Join rendered source blocks with two LF. File P/content C initial block:
Instructions from: P
C
Discovery deltas group removed, added, changed. Removed order follows prior array;
added/changed follow current array. Removed: The instructions from P no longer apply.
Added: New instructions apply from:
Instructions from: P
C
Replacement: The instructions changed:
Instructions from: P
C
Alternative changed rendering: The instructions from P changed. Here's the diff:
```diff
HUNKS
```
HUNKS is pinned diff package public createPatch(P,old,new,"","",{context:3}) output
from first @@, trailing whitespace trimmed. Use diff only when complete UTF-16
length is strictly shorter than replacement; otherwise replacement.

Entry K renders strings directly; other JSON uses ECMAScript JSON.stringify(value,null,2):
<context key="K">
VALUE
</context>
Changed: The context under "K" changed and supersedes the previous value:
<context key="K">
VALUE
</context>
Removed: The context under "K" no longer applies. Disregard it.

## NI05: unavailable sources

Existing discoverable project file that cannot be read makes complete core/instructions
unavailable. Initial unavailable observation commits no baseline, delivers no inbox item
and admits no provider attempt. Joined resume fails INSTRUCTIONS_UNAVAILABLE/503;
add instructions.blocked{sessionID,keys}. Input stays pending. Restore readability then
explicitly resume: original input executes once. After initialization unavailable sources
retain prior values; independent available changes may proceed. Observed absence yields
removal. Global missing/permission-denied reads are skipped; unexpected global scan
failure makes discovery unavailable. Global denial cannot substitute for project test.

Use genuine unprivileged filesystem permissions and verify ordinary read fails before
testing. Privilege bypass is setup failure, not pass/skip. Execute equivalent pinned
public baseline stimulus before runtime-equivalence claim; fresh discovery initialization/
reopen or observed watcher refresh required, not assumed chmod detection with disabled
watchers. Semantics derive from pinned definitions, but this real permission stimulus
requires independent runtime qualification before acceptance. M0F runner-gap remains historical, not automatically promoted.

## NI06: observations

instructions.updated{sessionID,revision,delta,text?} follows committed observation.
Initial has no text; later rendered update has text and one durable System message.
Unchanged observations do not increment revision. Revision is per-Session Instructions
revision, not a V2 aggregate cursor. Preserve durable identity/order and exact canonical
hashes; lowering to provider removes storage annotations.

## NI07/08: remaining obligations and checks

Successful compaction advances epoch; failure does not. Fork adopts newest values even
with older cutoff; move retains epoch and announces destination changes; committed revert
resets state while preserving legitimate pre-cutoff history. These integrations remain
pending until implemented/qualified. Guidance/skills/MCP/reference/plugin producers,
physical mode and final default activation remain original-goal obligations.

Require public black-box CRUD/chronology/discovery/unavailability/restart/retry/cancellation
and negative configuration/storage tests, retained regressions and independent review.
Public pinned SDK/HTTP reference operation details are in rust-m0f-public-contract.md v1.2;
use real exported APIs and owned profiles, never private replacement/SQL/fake sources.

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

## Pinned SDK bootstrap and public operations

Run Bun --no-env-file ABS_FIXTURE with cwd BASELINE. Set OPENCODE_NI_SDK_ENTRY
to the documented package-root export BASELINE/packages/sdk/src/index.ts. No source
inspection or private loader is needed. Dependencies/bootstrap are already installed.
Child environment contains allowlisted PATH/LANG plus owned HOME/XDG/OPENCODE_TEST_HOME
and declared fixture inputs. OS uid1000 supports ordinary owned-file chmod000 tests;
verify real denial rather than assuming it. No external provider/key or .env is used.

```ts
const { OpenCode } = await import(process.env.OPENCODE_NI_SDK_ENTRY!)
// OpenCode.create(options?: CreateOptions): Promise<Interface>
const sdk = await OpenCode.create({
  database: { path: ownedDatabase },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
  events: { persist: true },
  config: {
    directory: ownedConfig,
    project: true,
    content: JSON.stringify({
      model: "fixture/fixture-model",
      compaction: { auto: false },
      providers: {
        fixture: {
          package: "@opencode/ai/providers/openai",
          settings: { apiKey: "fixture", baseURL: loopback + "/v1", transport: "http" },
          models: { "fixture-model": {
            capabilities: { tools: true, input: ["text"], output: ["text"] },
            limit: { context: 200000, output: 32000 },
          } },
        },
      },
    }),
  },
})
try {
  const session = await sdk.session.create({
    id: "ses_fixture",
    location: { directory: ownedProject },
    model: { providerID: "fixture", id: "fixture-model" },
  })
  const inbox = await sdk.session.inbox.list({ sessionID: session.id })
  const page = await sdk.message.list({ sessionID: session.id, type: "user", order: "asc" })
  // {data:[messages],cursor:{...}}; follow returned cursors when present.
  const context = await sdk.session.context({ sessionID: session.id }) // array
  await sdk.session.wait({ sessionID: session.id }) // void; idle independently of outcome
  for await (const event of sdk.session.log({ sessionID: session.id, follow: false })) {
    // Durable events, then log.synced.
  }
} finally {
  await sdk.close()
}
```

This is the actual embedded public client with session/message/plugin/close and async
disposal. No standalone server is needed. Entry APIs are
sdk.session.instructions.entry.list/put/remove. Restore permissions, close the client
before reopening the same owned database, and retain all actual observations.

Optional passive capture, registered before prompting (no extra package import):

```ts
await sdk.plugin({
  id: "fixture.observe",
  async setup(ctx) {
    const registration = await ctx.session.hook("context", event => {
      captures.push(JSON.parse(JSON.stringify(event)))
    })
    return () => registration.dispose()
  },
})
```

Capture without mutation. Use same-ID prompt/resume clarification above; record actual
baseline errors, not proposed native503. Public loopback Responses fixtures are described
in rust-m0f-public-contract.md v1.2. All test-home/config roots precede SDK imports.

## NI v1.2 normative boundary amendments

These replace conflicting v1.1 wording. NI01–08, staged activation, discovery,
rendering and pending parity obligations remain unchanged.

### Delta/revision

```ts
type Hash = string // exactly64 lowercase hexadecimal characters
type Delta = Record<string, Hash | "removed">
type InstructionsUpdated = {
  event: "instructions.updated"
  sessionID: string
  revision: number
  delta: Delta
  text?: string
}
```

Delta is a source-keyed object, not an ordered array; removal marker is literal
"removed". First successful observation commits revision1 and available hashes
without chronological text/System message. Initial unavailable commits no revision.
Each later nonempty delta increments once; unchanged emits/increments nothing.
Rendered-empty deltas still commit revision without text. Revision/state/history
commit atomically; reopen continues committed revision without duplicate emission.

### Blob identity and hash-only state

Initial/current state stores source-key→hash maps only; dereference the single
content-addressed blob store. Do not persist dereferenced value snapshots in state
or execution claims. Canonical sorting is for hashing, not payload storage.
Preserve observed ECMAScript property enumeration order in blob payloads.

First DURABLY inserted payload for a hash wins across observations/Sessions; never
overwrite with a canonical-equivalent ordering. Within one observation the admission
hash→payload map takes the LAST source in supported source order for an equivalent
hash. If unseen, that candidate becomes the stored payload. This is canonical
identity behavior, not a speculative cryptographic-collision policy.

Entry listing reflects authoritative entry ordering, while model rendering from
stored maps dereferences retained blob ordering. A later Session may therefore
render first stored ordering while listing its own different equivalent ordering.
Frozen chronological text and authoritative entry input remain separate; no
redundant snapshot waiver is granted.

### Accepted JSON boundary

Accepted decoded JSON includes null/boolean/string/arrays/objects recursively and
FINITE IEEE754 binary64 numbers. Strings AND object keys may contain escaped lone
UTF-16 surrogates. Preserve them through entry storage/listing/rendering/hash/output;
never reject because native strings are UTF-8 or substitute U+FFFD/sentinels.

Decode raw numeric lexemes using ECMAScript number semantics before validation:
9007199254740993 becomes9007199254740992; negative zero serializes0.
Raw {"value":1e400} becomes nonfinite and fails INVALID_REQUEST/HTTP400; literal
Infinity is invalid JSON. SDK Infinity/NaN arguments are DIFFERENT: JSON.stringify
sends null, so successful null admission is not raw-nonfinite acceptance.

The262144-byte limit measures normalized ECMAScript JSON.stringify(value) UTF-8
bytes, not raw request bytes. A JSON string with a lone surrogate takes8 serialized
bytes, while the emoji string "😀" takes6. Canonical hashing uses the same string/
number semantics and recursive UTF-16 key sorting. Keep raw-wire probes so serializers
cannot hide the distinction. Pinned schema/decoder definitions establish expected
behavior; actual wire evidence remains required before acceptance. Parser limitations
are failing compatibility cases, not permission to narrow the contract.

## NI05 primary/auxiliary request qualification

Initial unavailable observation requires ZERO TOTAL provider requests. After restoring
readability, require one PRIMARY request, exactly one original visible input and an
empty consumed inbox item. Auxiliary title traffic is legitimate; retain/classify it,
not duplicate primary execution. Do not infer kind from prompt text or drop traffic.

Register passive public hooks before prompting (callbacks may return void/Promise<void>):

```ts
const modelRequests = []
const httpRequests = []
await sdk.plugin({
  id: "fixture.request-observer",
  async setup(ctx) {
    const model = await ctx.session.hook("model.request", event => {
      modelRequests.push({ sessionID: event.sessionID, agent: event.agent,
        model: event.model, kind: event.kind, baseURL: event.baseURL })
    })
    const http = await ctx.session.hook("http.request", async event => {
      httpRequests.push({ sessionID: event.sessionID, agent: event.agent,
        model: event.model, kind: event.kind, method: event.request.method,
        url: event.request.url, body: await event.request.clone().text() })
    })
    return async () => { await http.dispose(); await model.dispose() }
  },
})
```

kind is primary/title/compaction/generate. Model request hook supplies identity/kind/
routing, NOT message contents. Do not mutate events/routes/headers/requests.
Correlate each actual loopback wire request to its http.request observation by method,
URL and exact raw body, retaining occurrence identity for duplicates. Report unmatched
or ambiguous observations explicitly; preserve all traffic. Do not assert native503
on pinned baseline. The public first run observed title plus primary after restoration;
its initial pending/no-visible-user/no-provider and exactly-once delivery held, while
the old total-request count assertion failed. This is not a passing qualification.

## Public raw HTTP and native launch appendix

These are operation details, not a native runtime-equivalence claim.

### Pinned assembled HttpApi

Public @opencode/server/fetch exports ServerFetch.make(options?:ServerOptions), an
Effect returning (Request)=>Promise<Response> requiring Scope. Root supplies
OPENCODE_NI_SERVER_ENTRY=BASELINE/packages/server/src/fetch.ts and a fixture-local
public effect package link to the pinned installation; do not inspect source/private
helpers. Use the approved owned SDK options (separate DB, model fetching disabled,
events.persist:true) plus password:"fixture-password". No replacement services.

```ts
import { Effect, Exit, Scope } from "effect"
const { ServerFetch } = await import(process.env.OPENCODE_NI_SERVER_ENTRY!)
const scope = await Effect.runPromise(Scope.make())
try {
  const handler = await Effect.runPromise(
    ServerFetch.make({ ...ownedOptions, password: "fixture-password" })
      .pipe(Scope.provide(scope)),
  )
  const response = await handler(new Request(
    `http://baseline.local/api/experimental/session/${sessionID}/instructions/entries/test`,
    { method: "PUT", headers: {
        authorization: `Basic ${btoa("opencode:fixture-password")}`,
        "content-type": "application/json",
      }, body: String.raw`{"value":"\ud800"}` },
  ))
  const status = response.status
  const rawBody = await response.text()
} finally {
  await Effect.runPromise(Scope.close(scope, Exit.void))
}
```

Create first via authenticated POST /api/session with
{id:"ses_fixture",location:{directory:ownedProject},model:{providerID:"fixture",id:"fixture-model"}};
expect200 {data:SessionInfo}. Handler ready after construction. Optional actual TCP
uses Bun.serve({hostname:"127.0.0.1",port:0,fetch:handler}); stop during cleanup.
Close SDK before reopening its DB in handler, or use a separate owned database.

Send literal raw bodies, not JSON.stringify around cases being tested. Retain status,
headers and exact response text. Baseline entry put204/empty; list200 {data:[...]};
errors use public baseline JSON, NOT native M2 envelopes.

### Native candidate CLI / HTTP

Root supplies absolute BIN/BUN/HOST and owned DB/project/config/loopback paths:

```text
BIN agent --db ABS_DB --directory ABS_PROJECT
  --base-url http://127.0.0.1:PORT/v1 --model fixture-model
  --bun ABS_BUN --host ABS_HOST --timeout-ms 60000
  --tool-policy none --max-steps 4 --step-accounting logical
  --instructions v2 --instruction-config ABS_CONFIG --restart-recovery managed
```

Only a candidate implementing NI accepts new flags; retained4ff is not NI-capable.
Agent readiness {event:"ready",protocol:"m2a/2"}. LF-terminated JSON commands:

```json
{"id":1,"op":"session.create","sessionID":"s"}
{"id":2,"op":"session.prompt","sessionID":"s","itemID":"root","text":"fixture","resume":true}
{"id":3,"op":"session.history","sessionID":"s"}
{"id":4,"op":"session.resume","sessionID":"s"}
{"id":5,"op":"session.awaitIdle","sessionID":"s"}
{"id":6,"op":"close"}
```

Reply {id,ok:true,result} or {id,ok:false,error:{code,message}}; interleaved events,
correlate by ID. Resume joins outcome, awaitIdle ignores outcome. Existing public
M2A/M2B/M3C contracts govern unrelated commands/limits; NI requirements override
only documented additions.

HTTP: replace agent with serve, add --port 0, set synthetic
OPENCODE_RUST_HTTP_TOKEN matching [A-Za-z0-9_-]{32,128}. Readiness m2b/2 includes url.
POST /experimental/m2/command and GET /experimental/m2/events use Bearer token.
Consume connected before later-event assertions; its protocol is m2b/2 under
the M3C public override, superseding older M2B examples. SSE event:NAME plus JSON data:,
live-only/no replay.

Native provider appends /chat/completions to base URL; above profile sends
POST /v1/chat/completions. Reply200 text/event-stream:

```text
data: {"choices":[{"index":0,"delta":{"content":"fixture answer"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]

```

Retain request bodies/System contents/events; use explicit gates and bounded cleanup.

## NI03 v1.3 preparation-boundary correction

This replaces conflicting earlier NI03 wording; NI01–08 identifiers and other
contracts remain stable. Initial preparation observes before inbox delivery.
Subsequent provider-attempt preparation reloads sources, observes current values
and reloads committed context, INCLUDING generic pre-output retries.

A mutation never changes an already-issued request. It may become visible on the
next preparation within the SAME logical Step. Managed process recovery performs
fresh preparation from durable history/source state; it is not restoration of the
reference runner's transient retry preparation. Idle reopen likewise observes
current sources when execution next prepares.

For observedA → durably stored/unobservedB → retry/recovery: retain epoch baselineA,
commit one chronological updateB before the next request; do not replace epoch
baseline with B. If B already committed before crash, do not duplicate it. Persist
delta/blobs/current maps/frozen chronology atomically, retaining revision continuity.

Pinned restart begins a fresh drain, not a promise to resume the same transient
Step/Physical Attempt. Native M3D durable counters remain governed by their existing
contract; matching Instructions preparation does NOT authorize resetting counters.

Genuine public gated-retry AND managed-restart reference probes are qualification
prerequisites. NI05 unavailability success does not establish these boundaries.
No runtime pass for these separate cases is inferred from source definitions.

## NI v1.3 public retry/restart operation appendix

OpenCode.create(approvedOptions) and ServerFetch.make(approvedOptions) automatically
start recovery of surviving execution claims. No SDK restartRecovery flag/private
resume helper. Use persistent owned DB/project/provider/config; confirm old actual
owner is dead before reopening. This is source-supported; actual probe still required.

To observe startup, configure an owned local plugin directory in PUBLIC config:

```ts
config: { directory: ownedConfig, project: true,
  content: JSON.stringify({ ...approvedProviderConfiguration,
    plugins: [ownedObserverDirectory] }) }
```

Neither late sdk.plugin nor creation plugins:[observer] provides a safe before-
recovery observation barrier. Create ownedObserverDirectory/index.ts BEFORE launch:

```ts
import { appendFile } from "node:fs/promises"
const record = value => appendFile("/OWNED/observations.jsonl", JSON.stringify(value)+"\n")
export default {
  id: "fixture.startup-observer",
  async setup(ctx) {
    const registrations = []
    registrations.push(await ctx.session.hook("context", event => record({hook:"context",event})))
    registrations.push(await ctx.session.hook("model.request", event => record({
      hook:"model.request", event:{sessionID:event.sessionID, agent:event.agent,
        model:event.model, kind:event.kind, baseURL:event.baseURL} })))
    registrations.push(await ctx.session.hook("http.request", async event => record({
      hook:"http.request",sessionID:event.sessionID,kind:event.kind,
      method:event.request.method,url:event.request.url,body:await event.request.clone().text()})))
    registrations.push(await ctx.session.hook("retry", event => record({hook:"retry",event})))
    return async () => { for (const registration of registrations.reverse()) await registration.dispose() }
  },
}
```

Use a real owned pathname; same configured plugin on reopen. Capture without mutation.
It activates with Location plugins before model execution. Correlate actual wire by
method/URL/raw body and occurrence; retain auxiliary traffic.

Crash recipe: parent retains loopback provider URL; child SDK owns persistent profile.
Observe primaryA and hold response; public putB acknowledges; confirm B has not yet
produced an instruction update. SIGKILL actual child, await death WITHOUT SDK close.
New child opens same DB/project/provider/config; automatic recovery prepares fresh.
Require epochA, one chronologicalB before recovered primary, restart notice and no
duplicate original user. Persisted logs/events.persist:true and configured observer
capture startup; don't demand startup events through a late live subscription.

Generic retry: gate first PRIMARY; acknowledge putB; release503 application/json:
{"error":{"message":"fixture server busy","type":"server_error"}}
with x-should-retry:true. Later primary succeeds, auxiliary traffic classified separately.
Require PUBLIC retry hook attempt2 and durable session.retry.scheduled with Session ID,
assistantMessageID,attempt2,at deadline,structured error. Link fresh context/retried
wire to it; this distinguishes Core preparation from provider-internal resend.
Pre-output retry keeps assistant identity and admits no new input. These recipes
are not runtime passes; qualification remains required.


## v1.4 NI06 amendment: durable text and provider preparation

This amendment supersedes conflicting v1.3 provider-wire expectations; NI01–08
remain stable. Accepted UTF-16 content stays lossless in entry admission/listing,
blob payloads, canonical hashes, frozen chronological text and public history.
Passive context/compaction observations retain rendered text including lone code
units. model.request provides identity/routing, not message content.

The transient prepared provider request is normalized to well-formed Unicode
before protocol lowering. Actual http.request and provider wire therefore carry
U+FFFD for each unpaired surrogate in actual request strings. Valid pairs remain
unchanged. Apply recursively to strings/property names, preserving array order
and ordinary ECMAScript enumeration, without canonical sorting. If normalized keys
coincide, the last enumerated original property supplies the value with ordinary
overwrite ordering. Apply only to relevant existing request shapes; no invented
public fields or testing endpoints. Never persist the normalized copy.

Normalize code units before JSON serialization, never serialized text by search
and replacement. Literal six ASCII characters `\ud800` remain those characters.
Pretty-JSON object rendering can contain literal surrogate escape text: do not
decode/sanitize that text again. Actual lone U+D800 stays lone in context/history
and becomes U+FFFD on provider wire; an emoji pair remains unchanged throughout.

Recorded pinned Responses retry evidence retains U+D800 in context and durable
update text while matching HTTP carries U+FFFD. Earlier escaped-surrogate wire
expectation was an incorrect oracle. Preserve raw HTTP evidence and assert decoded
content at its genuine protocol location. Native Chat behavior remains unqualified
until run; CRUD/hash/size/revision obligations are unchanged.

Reference restart cleanup failed in a test helper. Correct owned lifecycle,
preserve original failures and report cleanup errors separately; obtain unmasked
restart evidence before NI03 acceptance. No restart outcome is inferred.


## NI03 pinned-reference restart proof (v1.4 operation clarification)

No reference event named recovery.started is required; native events/counters
remain separate obligations. Require the complete public chain: hold original
identified input's primary request with baseline A; PUT B acknowledged with no
chronological B update yet; SIGKILL actual SDK owner without graceful close and
record death; reopen the same database/project/provider/config profile with its
configured passive observer installed before startup recovery. Do not submit a
new prompt to wake recovery.

Require durable session.synthetic with metadata.notice="restart", description
"Continuing after restart", and exact text:
The server restarted while you were working. Continue from where you left off without repeating completed work.
Then require session.execution.started and successful completion. Public context
uses type="synthetic" plus metadata.notice="restart", not a subtype field.

Recovered preparation retains baseline A plus exactly one chronological B update
before its primary request. Original user ID/text is visible once, with one
admission/delivery and no pending duplicate. Deduplicate replayed log snapshots
by durable identity, retaining restart and update identities. Instruction updates
are separate System messages with instructions provenance. Check complete rendered
context blocks rather than bare scalar strings, preserving v1.4 wire boundaries.
The r2 artifact's seq7 notice/seq8 start/seq9 update/seq15 success are observations,
not a clean qualification pass: assertion and cleanup errors still require repair.


## NI03 pinned-reference retry correlation (v1.4 operation clarification)

User inbox ID differs from generated assistant message ID. Identify original
admission/delivery by its inboxID. Derive the first matching session.step.started
from completed deduplicated history and retain its assistantMessageID. A held
HTTP request does not guarantee this event in a concurrent log snapshot; synced
only completes that snapshot. Preserve pre-release initial A/no-B evidence. Require
session.retry.scheduled for that Session/assistant with attempt2, numeric at and
structured error for the induced503; subsequent step.started and successful
step.ended retain that assistant ID. Repeated step.started across attempts is
expected. Public retry hook has no assistantMessageID: correlate Session,
agent/model, attempt2, induced error and controlled phase instead.

Require two correlated primary wire requests, one user admission/delivery,
chronological B before request2 and no duplicate update. These passive hook and
durable scheduled facts distinguish Core generic retry from provider resending.
Match complete rendered api/retry baseline/update blocks in context/history/wire;
bare before, isolated U+FFFD or changed-and-supersedes text are insufficient.

For the controlled two-attempt reference scenario, completed durable order is
startX → scheduled retryX → one chronological B update → second startX → successful
endX → execution success. Missing final events fail; do not replace them with
sleeps. Correlate hook observation order between matching primary HTTP observations,
retaining retry decision/delay and scheduled timestamp without requiring exact
callback-time arithmetic equality. Pre-release step.started is not required.
