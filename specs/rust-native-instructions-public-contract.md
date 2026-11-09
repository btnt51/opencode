# Native Instructions — public contract v1.1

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

Observe before initial inbox delivery and at logical Step boundaries. Initial
observation establishes an epoch baseline without chronological System text. Later
changes/removals freeze exact rendered text once in ordered history. Unchanged values,
retries/reopen do not duplicate updates. Per-attempt preparation reloads committed
baseline/history without re-observing mid-Step mutations. Persist initial/current
values and revisions through restart.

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
has NOT yet been executed. M0F runner-gap remains historical, not automatically promoted.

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
