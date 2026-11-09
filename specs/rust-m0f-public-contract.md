# M0F Instructions corpus — public contract v1.2

Coordinator-approved contract for reusable reference evidence. Task
`instructions-corpus`; immutable baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`; requirements M0F01–08.
Implementation and validation are not yet complete. This does not qualify native
Rust Instructions or close full M0/M3.

## CLI and publication

```text
bun --no-env-file rust/tools/run-instructions-corpus.ts --describe
bun --no-env-file rust/tools/run-instructions-corpus.ts --baseline-root ABS --bun ABS [--case M0F01|M0F02|M0F03|M0F04|M0F05|M0F06|M0F07] [--output ABS]
```

Describe is exclusive. Other runs require absolute baseline/Bun paths; output,
when supplied, is absolute. Reject positional, unknown, duplicate, conflicting
and missing-value arguments. Full runs select all seven cases in printed order;
M0F08 is an evidence gate applying to every selected case, not a selectable case.

Invalid arguments exit2 with empty stdout and sanitized `error: USAGE: ...`.
Preflight/provenance/bootstrap failures exit1 with empty stdout. Completed reports
exit0 for pass,1 for any failure,3 for required unproven evidence without failure.
Publication failure exits1 with empty stdout and preserves previous output.

Emit exactly compact JSON plus one LF. With output, serialize completely, write
an owned sibling temporary file and atomically rename before stdout. Artifact and
stdout bytes match. Remove owned publication temporaries on failure. Logs never
enter stdout. No native comparison flag exists in this version.

Describe emits this exact shape, with deterministic case/clause order and no
runtime paths, observations, identities or timestamps; no runtime launch/writes:

```ts
{
  schema_version: 1,
  task: "instructions-corpus",
  baseline_commit: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
  cases: [{ id: "M0F01", clauses: [{ id, requirement, lane, expectation }] }],
  evidence_requirement: "M0F08",
}
```

All seven cases and their clauses below appear; requirement equals case ID.

## Provenance, isolation and cleanup

Inherit strict pinned-source, dirty/extra-runtime/import-escape, isolation and
cleanup principles from M0E public contract v1.2. Verify actual loaded workspace
production files and their Git blobs/content hashes, not just HEAD/import labels.
Record actual Bun identity/version/hash. Preserve pinned package resolution;
never install, replace sources, fall back to another checkout, substitute private
services or inspect/edit application SQL.

Preflight categories: INPUT_UNAVAILABLE, BASELINE_DIRTY, BASELINE_EXTRA_RUNTIME,
BASELINE_IMPORT_ESCAPE, BASELINE_IDENTITY, BOOTSTRAP_FAILED, OUTPUT_PUBLICATION.
Use disposable isolated configuration/state and loopback synthetic credentials.
Never read user profiles, credentials or .env; child Bun uses --no-env-file too.

Lanes are library (exported Instructions), sdk-http (real SDK/assembled authenticated
HttpApi), native-provider (recognized Responses operations/checkpoints). Public
ServerFetch.make may serve the assembled HttpApi via standard Request/Response
and Bun.serve. No replacement business logic. Use separate databases or confirm
scope closure before sequential reopen. Await SDK close/asyncDispose and HTTP scope
closure. Release gates, close streams/listeners, terminate/reap owned process trees
and remove owned state. Record actual termination, including after SIGKILL.

Operation/start deadline75s; each case300s plus bounded teardown. Incomplete cleanup
adds CLEANUP_FAILED and fails the report. Continue independent cases after ordinary
failures when safe. Aborted executable clauses fail CASE_ABORTED; retain the explicit
unproven integration clause. Successful reports cannot hide operational errors.

## Public SDK/provider profile

Use OpenCode.create from @opencode/sdk without embedding overrides:

```ts
{
  database: { path: ABS_DB },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
  events: { persist: true },
  config: {
    directory: ABS_CONFIG,
    project: true,
    content: JSON.stringify({
      model: "fixture/fixture-model",
      compaction: { auto: false },
      providers: {
        fixture: {
          package: "@opencode/ai/providers/openai",
          settings: {
            apiKey: "fixture", baseURL: LOOPBACK + "/v1", transport: "http",
            compaction: { type: "native" },
          },
          models: {
            "fixture-model": {
              capabilities: { tools: true, input: ["text"], output: ["text"] },
              limit: { context: 200000, output: 32000 },
            },
          },
        },
      },
    }),
  },
}
```

The configured endpoint is stable across reopen/move. Register public Promise
plugins using creation plugins or sdk.plugin. Passive hooks must not mutate
messages/options/headers/routing/bodies. Context hook fields are
`{sessionID,model,system:Array<SystemPart>,messages:Array<Message>,options,agent,tools}`.
Compaction hook adds optional result; leave it unset except labelled hook-summary.
Model.request exposes only `{sessionID,agent,model,kind,baseURL?,headers}`, not
messages/system/request. Http.request exposes `{sessionID,agent,model,kind,request}`;
read request.clone(), leaving the original untouched. Capture wire requests at
the owned server independently. Request kind is primary/compaction/title/generate.

History/epoch assertions use actual passive context/compaction snapshots and
durable history/events. Wire assertions use actual provider lowering/checkpoints.
Responses lowers system into instructions and messages into input. This fixed HTTP
profile defaults store:false and does not use WebSocket incremental continuation.
Require full lowered requests and exact checkpoint reuse. Preserve unexpected
continuation IDs and report a profile discrepancy, never invent expanded wire
requests or silently relax the profile. A future incremental profile requires a
paired contract amendment and fully linked predecessor/delta evidence.

## Exported library boundary

Import Instructions from @opencode/core/instructions/index and Effect/Option/Schema
from effect. These are exported library tests, not durable-runner integration.

```ts
type Json = Schema.Json
type Values = Readonly<Record<string, Instructions.Hash>>
type Delta = Readonly<Record<string, Instructions.Hash | "removed">>
interface Source {
  readonly key: Instructions.Key
  readonly read: Effect.Effect<Json | Instructions.Unavailable | Instructions.Removed>
  readonly initial: (value: Json) => string | undefined
  readonly changed: (previous: Json, current: Json) => string | undefined
  readonly removed: (previous: Json) => string | undefined
}
type List = ReadonlyArray<Source>
type ReadResult = ReadonlyArray<{ readonly key: Instructions.Key; readonly value: Json | Instructions.Unavailable | Instructions.Removed }>
interface Admission { readonly delta: Delta; readonly blobs: Readonly<Record<string, Json>> }
interface Definition<A> {
  readonly key: Instructions.Key
  readonly codec: Schema.Codec<A, Json>
  readonly read: Effect.Effect<A | Instructions.Unavailable | Instructions.Removed>
  readonly render: {
    readonly initial: (current: A) => string
    readonly changed: (previous: A, current: A) => string
    readonly removed?: (previous: A) => string
  }
}
make<A>(source: Definition<A>): List
combine(values: ReadonlyArray<List>): List
read(value: List): Effect.Effect<ReadResult>
diff(observed: ReadResult, previous?: Values): Effect.Effect<Admission, Instructions.InitializationBlocked>
renderInitial(value: List, values: Readonly<Record<string, Json>>): string
renderUpdate(value: List, previous: Readonly<Record<string, Json>>, delta: Readonly<Record<string, Option.Option<Json>>>): string
hash(value: Json): Instructions.Hash
applyHashDelta(values: Values, delta: Delta): Values
```

Use actual exported empty/unavailable/removed values, never JSON lookalikes as
sentinel inputs. Keys match `^[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._/-]*$`;
hashes are64 lowercase hexadecimal characters. Canonical JSON recursively sorts
object keys and preserves array order. Rendering preserves source order and joins
blocks with two LF characters. Identical values produce no new delta/blob;
unavailable with prior hashes produces no replacement/removal; removed differs.

DuplicateKeyError has tag Instructions.DuplicateKeyError, key and message
`Duplicate instruction key: KEY`. InitializationBlocked has tag
Instructions.InitializationBlocked, keys and message
`Instruction initialization blocked by unavailable sources: KEYS` (comma-space join).

Report values encode `{kind:"value",value:JSON}`, `{kind:"unavailable"}` or
`{kind:"removed"}`; Option uses `{kind:"some",value:JSON}`/`{kind:"none"}`.
Errors encode `{tag,message,key?,keys?}`. These are report encodings only; never
serialize closures, Effect internals, stacks or private causes.

## HTTP/SDK lifecycle

Use synthetic ses_/msg_ IDs and retain actual IDs. Corresponding SDK methods
unwrap data envelopes. HTTP uses synthetic Basic opencode:PASSWORD; redact secrets.

| Operation | HTTP | Success |
| --- | --- | --- |
| Create | POST /api/session `{id,location:{directory},model?:{providerID,id}}` |200 `{data:SessionInfo}` |
| Prompt | POST /api/session/:S/prompt `{id,text,delivery?,resume?}` |200 `{data:InboxUser}` |
| Entries | GET /api/experimental/session/:S/instructions/entries |200 `{data:[{key,value}]}` |
| Put | PUT same/:key `{value}` |204 |
| Remove | DELETE same/:key |204 |
| Fork | POST /api/session/:S/fork `{before?:messageID}` |200 `{data:SessionInfo}` |
| Move | POST /api/session/:S/move `{directory,delivery?}` |204 |
| Compact | POST /api/session/:S/compact `{id?,delivery?}` |200 `{data:InboxCompaction}` |
| Revert stage | POST /api/session/:S/revert/stage `{messageID,files:false}` |200 `{data:Revert}` |
| Revert clear | DELETE /api/session/:S/revert |204 |
| Revert commit | POST /api/session/:S/revert/commit |204 |
| Context | GET /api/session/:S/context |200 `{data:[SessionMessage]}` |
| Wait | POST /api/experimental/session/:S/wait |204 |
| Durable log | GET /api/experimental/session/:S/log?follow=false[&after=N] |SSE plus synced marker |

Entry key pattern is `^[a-z0-9][a-z0-9._-]*$`. Compact JSON.stringify(value)
including quotes/escaping is limited to262144 UTF-8 bytes: equality succeeds,
overflow413 without mutation. Invalid key400, unknown Session404. Preserve actual
error JSON. Lists sort by key; absent removal is a no-op.

For test=A initial text is `<context key="test">\nA\n</context>`. Change to B:
`The context under "test" changed and supersedes the previous value:\n<context key="test">\nB\n</context>`.
Removal: `The context under "test" no longer applies. Disregard it.`

Durable events retain `{id,type,created,data,durable:{aggregateID,seq,version},location?,metadata?}`.
Relevant data: instructions.updated `{sessionID,delta,text?}` (version2);
compaction.started `{sessionID,reason:"manual"|"auto",recent,inputID?}`;
compaction.ended `{sessionID,reason,model,providerState?,providerContext?,text,recent,cost,tokens}`;
compaction.failed `{sessionID,reason,error:{type,message,status?},inputID?,cost,tokens}`.
Event types have session. prefix. Log synced is `{type:"log.synced",aggregateID,seq?}`.
Initial observation establishes baseline without chronological text; later frozen
updates are public system messages. Preserve sequence order. Persist events on
initial open and reopen; never require replay from a live-only subscription.

## Real native Responses fixtures

Each SSE record is data: compact JSON followed by two LF; no Chat [DONE]. Primary:

```json
{"type":"response.output_item.added","output_index":0,"item":{"type":"message","id":"out_1","role":"assistant","content":[]}}
{"type":"response.output_text.delta","output_index":0,"content_index":0,"item_id":"out_1","delta":"fixture answer"}
{"type":"response.output_item.done","output_index":0,"item":{"type":"message","id":"out_1","role":"assistant","content":[{"type":"output_text","text":"fixture answer"}]}}
{"type":"response.completed","response":{"id":"resp_1","status":"completed","output":[{"type":"message","id":"out_1","role":"assistant","content":[{"type":"output_text","text":"fixture answer"}]}],"usage":{"input_tokens":20,"output_tokens":4,"total_tokens":24}}}
```

Session strategy prefers POST /v1/responses with input containing
`{type:"compaction_trigger"}`. Success HTTP200 text/event-stream:

```json
{"type":"response.completed","response":{"id":"resp_cmp","status":"completed","output":[{"type":"compaction","id":"cmp_fixture","encrypted_content":"opaque-fixture"}],"usage":{"input_tokens":20,"output_tokens":4,"total_tokens":24}}}
```

Subsequent primary requests reuse that exact checkpoint. Success epoch evidence
links initialA/chronologicalB, matching compaction start/end, completion checkpoint,
same provider/model/route, and subsequent baselineB without obsolete update
chronology. Earlier real user messages may remain; do not require their deletion.

Endpoint lane uses real public layers (not private test runtime):

```ts
import { Effect, Layer } from "effect"
import { LLM, LLMClient, LLMRequest, Message } from "@opencode/ai"
import { OpenAI } from "@opencode/ai/providers"
import { RequestExecutor } from "@opencode/ai/route"

const result = await Effect.runPromise(Effect.gen(function* () {
  const model = OpenAI.configure({ apiKey: "fixture", baseURL: loopback + "/v1" }).responses("fixture")
  const request = LLM.request({ model, prompt: "original" })
  const compacted = yield* LLMClient.compact(request)
  const following = yield* LLMClient.generate(LLMRequest.update(request, {
    messages: [...compacted.replacement, Message.user("after checkpoint")],
  }))
  return { compacted, following }
}).pipe(Effect.provide(LLMClient.layer.pipe(Layer.provide(RequestExecutor.fetchLayer)))))
```

Endpoint POST /v1/responses/compact returns HTTP200 JSON:

```json
{"object":"response.compaction","output":[{"type":"compaction","id":"cmp_fixture","encrypted_content":"opaque-fixture"}],"usage":{"input_tokens":20,"output_tokens":4,"total_tokens":24}}
```

Following /v1/responses input contains exact checkpoint and after checkpoint;
generated text matches fixture. This is transport evidence, not Session persistence.
LLMClient.compact(CompactionRequest, EndpointCompactOptions?) returns
Effect<CompactionResponse,AIError,LLMClientService>; trigger overload takes
CheckpointRequest/TriggerCompactOptions and returns CompactionCheckpointResponse.
Endpoint mechanism optionally endpoint; trigger mechanism required trigger.
Generate(LLMRequest,StreamOptions?) returns Effect<LLMResponse,AIError,LLMClientService>.

Failed compaction responds only to the identified compaction request: HTTP400,
application/json, x-should-retry:false, body
`{"error":{"message":"fixture invalid request","type":"invalid_request_error","code":"invalid_request_error"}}`.
Require compaction.failed, no new installed checkpoint, and subsequent primary
context retaining prior epoch/chronology. Preserve earlier checkpoints and raw
structured public errors. Hook-supplied summary is separate compatibility evidence.

## Immutable catalogue

IDs are case prefix plus suffix below, in printed order. Thirty clauses total:
29 executable and one explicitly unproven integration clause.

| Case | Clauses/expectations | Lane |
| --- | --- | --- |
| M0F01 | .crud JSON primitives/object/array/null,replace/remove/reinsert/absent remove; .order ascending keys; .isolation separate Sessions; .reopen durable entries; .key invalid-key/unknown-Session status; .bytes262144 accepted/262145 rejected without mutation |sdk-http|
| M0F02 | .initial entry/builtin/discovered baseline; .changed A-to-B next-boundary chronology; .removed exact removal text; .unchanged no new entry delta; .reopen frozen chronology durable; .request-order actual public context order |sdk-http|
| M0F03 | .initial-blocked unavailable init fails; .retain prior value survives unavailable; .removed explicit removal differs; .hash-order canonical hashes,array/source order,duplicate rejection; .recovery available changed delta; .runner-gap unavailable-source durable integration unproven |library except runner-gap sdk-http|
| M0F04 | .trigger Session trigger/checkpoint/reuse; .endpoint exported-AI endpoint/replacement/reuse; .epoch-success currentB baseline after success; .epoch-failure prior epoch after failure; .hook-summary labelled public summary override |native-provider except hook-summary sdk-http|
| M0F05 | .latest-cutoff newest projected parent values despite older cutoff; .isolation copied entries/later mutations independent |sdk-http|
| M0F06 | .epoch earlier epoch retained; .destination destination AGENTS changes chronological; .reopen durable destination/chronology with stable routing |sdk-http|
| M0F07 | .stage-clear reversible without instruction reset; .commit-reset next request fresh current baseline |sdk-http|

Use independent isolated profiles and explicit request gates, not timing sleeps.
Require next execution boundaries through additional admitted input where needed.
Automatic compaction stays disabled. Fork after parentB has been projected, with
cutoff before an older message. Revert uses files:false.

M0F03.runner-gap remains unproven with
NO_PUBLIC_DETERMINISTIC_UNAVAILABLE_SOURCE_STIMULUS for this qualified profile.
Library proof cannot promote it to pass. A failure-free full run exits3. Broader
producers/plugin domains and unavailable-source integration remain obligations;
this reason does not claim impossibility for all future public configurations.

## Evidence schema

```ts
{
  schema_version: 1, task: "instructions-corpus", baseline_commit: PIN,
  status: "pass" | "fail" | "unproven", selected_cases: string[],
  provenance: {
    baseline_root: string, head: string, verified: boolean,
    bun: { path: string, version: string, sha256: string },
    inputs: [{ path: string, git_blob: string | null, sha256: string }],
    loaded: [{ path: string, git_blob: string, sha256: string }], options: JSON,
  },
  operations: [{
    id: string, case_id: string, lane: "library" | "sdk-http" | "native-provider",
    ordinal: integer,
    kind: "library" | "sdk" | "http" | "event" | "provider" | "lifecycle" | "hook",
    request: JSON, response: JSON,
    raw: { request: string | null, response: string | null },
    error: null | { code: string, message: string },
  }],
  clauses: [{
    id: string, requirement: string, lane: "library" | "sdk-http" | "native-provider",
    status: "pass" | "fail" | "unproven", expectation: string,
    operation_ids: string[], reason: string | null,
  }],
  mappings: [{ kind: string, semantic: string, raw: JSON }],
  coverage: [{ requirement: string, status: "pass" | "fail" | "unproven", clause_ids: string[] }],
  summary: { cases: { total, pass, fail, unproven }, clauses: { total, pass, fail, unproven } },
  cleanup: {
    scopes_closed: boolean, processes_stopped: boolean, resources_closed: boolean,
    state_removed: boolean, identities: [{ role: string, pid: integer, stopped: boolean }],
    paths: [{ path: string, removed: boolean }],
  },
  errors: [{ code: string, case_id: string | null, operation_id: string | null, message: string }],
}
```

Integers are nonnegative. Operation IDs unique; ordinals strictly increase. Every
selected clause appears once and links actual evidence; predefined runner-gap may
have no operation references. Semantic mappings supplement retained raw IDs/fields,
never replace bodies, content, errors, sequences, routes or checkpoints.

HTTP/provider request is `{method,url,headers,redacted_headers,body}`; response is
`{status,headers,body}`. Header names lowercase; redact authorization to [REDACTED]
and include its name in redacted_headers before retaining raw header text. No
redactions means empty list. No body is null; HTTP204 body null/raw.response empty
string. JSON preserves parsed values and raw serialized body. SSE body is complete
actual text; retain individual parsed events separately in order. Void is null;
no undefined, functions, nonfinite numbers or omitted required properties.

Hook request is `{hook,sessionID,agent,model,kind?}`; response is captured public
hook fields. Correlate with Session/model/kind and actual ordered wire evidence.
Never label a hook snapshot as transmitted HTTP body.

Aggregation: fail above unproven above pass. Coverage contains selected requirements
in case order followed by M0F08, which references all selected clauses without
adding a31st clause. M0F08 fails missing provenance/evidence/cleanup, otherwise
reflects selected completeness. Summary cases counts selected cases only.

Native Instructions, broad discovery/guidance/skill/MCP/reference producers,
durable unavailable-source integration and remaining M0–M8 scope are not waived.

## Runtime qualification amendment v1.2

All30 clauses, eight requirements, three lanes, CLI/report schemas and exits are
unchanged. First genuine full execution observed24 pass,5 fail,1 unproven; the
failures identify fixture setup/oracle defects, not permission to edit the pinned
application or relabel failed observations as passes.

For discovery-dependent M0F02/M0F06, project discovery must be enabled. The public
config.project flag controls both project configuration and instruction discovery.
Establish owned home/config/project roots before baseline imports, use
OPENCODE_TEST_HOME and owned XDG paths, and keep upward discovery inside owned
roots (an owned Git anchor if needed). Record actual options/paths. Preserve all
AGENTS origin/destination, epoch, reopen and stable-route assertions.

For M0F07.commit-reset, revert removes the selected projected message/suffix
inclusively, not legitimate earlier history or historical durable-log facts.
Require currentB/noobsoleteA in the new epoch baseline, a fresh post-commit
instructions.updated delta containing hashB without chronological text, no NEW
obsolete A-to-B announcement after commit when B is unchanged, preserved projected
prefix and removed selected suffix. An updateB preceding the selected boundary
remains legitimate: preserve its identity/order. Do not require its disappearance
from historical messages/logs. Do not demand private initialization metadata;
public initial-shaped delta/hash and absent text are the required observation.

For M0F08, graceful acknowledgement, process termination and filesystem removal
are separate facts. Once all owned processes are actually proved stopped, attempt
removal of every owned disposable state directory even if scope/resource close
acknowledgements were unavailable. Keep false acknowledgement flags and original
operational/cleanup errors; state_removed independently reflects actual removal.
Never delete unowned outputs or turn process death into a false successful scope
closure. A controlled operational kill remains failed even after state removal.
An explicit cleanup-failure fixture retains completed clause results but global
CLEANUP_FAILED/exit1, including when actual cleanup booleans are all true.
