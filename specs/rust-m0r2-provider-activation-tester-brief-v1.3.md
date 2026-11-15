# Public tester brief v1.3 — provider activation

Task `M0.32.r02.activation`, AV01–06. First return plan; wait READY.
Own only `rust/e2e/tests/provider-activation/`. No production/source/old helpers reads,
introspection, mocks or installs. Report actual verdict by message.

AV01–02: public component. Imports Provider/Integration/Credential/Bus/Location from
matching @opencode/core/* exports; Database from @opencode/core/database/database;
AbsolutePath from @opencode/schema/schema; Global from @opencode/util/global;
LayerNode from @opencode/util/effect/layer-node; Effect from effect.
Before imports use clean env and separate owned /tmp root outside repository.
paths has nine strings home/data/cache/config/state/tmp/bin/log/repos under root.

```ts
const layer = LayerNode.compile(
  LayerNode.group([Provider.node, Integration.node, Credential.node, Bus.node]),
  { replacements: [
    Global.node.replace(Global.layerWith(paths)),
    Database.node.replace(Database.configured({path: ":memory:"})),
    Location.node.replace(Location.boundNode(
      Location.Ref.make({directory: AbsolutePath.make(cwd)}), {discovery:false},
    )),
  ] },
)
await Effect.runPromise(Effect.gen(function* () {
  const integrations = yield* Integration.Service
  const providers = yield* Provider.Service
  const integrationID = Integration.ID.make("av-int")
  yield* integrations.transform((editor) => {
    editor.update(integrationID, (entry) => { entry.name = "AV Integration" })
    editor.method.update({integrationID, method:{type:"env",names:["AV_A","AV_B"]}})
  })
  yield* providers.transform((editor) => {
    editor.add({info:{...Provider.Info.empty(Provider.ID.make("av-a")),
      integrationID,activation:"auto"},models:[]})
    // Other definitions follow the table.
  })
  const definition = yield* providers.get(Provider.ID.make("av-a"))
  const definitions = yield* providers.all()
  const eligible = yield* providers.available()
}).pipe(Effect.provide(layer), Effect.scoped))
```

get returns Info|undefined; all/available return Info arrays. Info.empty sets
id/name=id/activation=auto/package="". Editor methods synchronous; transforms scoped.

| suffix (av-) | activation | integrationID | sourceConnection |
| --- | --- | --- | --- |
| d | disabled | av-int | omitted |
| e | enabled | av-int | omitted |
| a | auto | av-int | omitted |
| i | auto | omitted; no matching integration | omitted |
| m | auto | av-missing (not registered) | omitted |
| b | enabled | av-int | {type:"env",name:"AV_A"} on editor.add |

None→AV_A=A→only AV_B=B→none: expected available suffix sets
{e,i}→{e,i,a,b}→{e,i,a}→{e,i}. all() always six; get(av-d) exists.

AV03–04: real ServerProcess from @opencode/server/process. Options hostname127.0.0.1,
port0,password AV_PASSWORD,database:{path:":memory:"},models:{fetch:false,snapshot:true},
config:{directory:owned,file:owned,project:false},fs:{filewatcher:false,fff:false}.
start<never,never> scoped; address.port builds origin; shutdown waits, not disposal.
Use Effect.scoped and execute HTTP inside Effect.promise.
Basic opencode:AV_PASSWORD. GET /api/provider?location[directory]=<encodedcwd>200:
{location:{directory},data:Info[]}; GET /api/provider/:id with same query200:
{location:{directory},data:Info}, even ineligible. Info requires id/name/activation/package;
optional canonical/integrationID/settings/headers/body. activation auto|enabled|disabled.
Each phase: list plus GET alibaba/google-vertex/amazon-bedrock, separately checking
activation and presence only in list. Oracle:

| Phase/input | alibaba | google-vertex | amazon-bedrock |
| --- | --- | --- | --- |
| F0 Config{}; no markers | auto/absent | auto/absent | auto/absent |
| F1 DASHSCOPE_API_KEY=AV_KEY | auto/present | auto/absent | auto/absent |
| F2 remove key | auto/absent | auto/absent | auto/absent |
| F3 providers.alibaba.name=AV Alibaba | enabled/present | auto/absent | auto/absent |
| F4 Config{}; GOOGLE_CLOUD_PROJECT=av-project | auto/absent | enabled/present | auto/absent |
| F5 remove project; AWS_PROFILE=av-profile | auto/absent | auto/absent | enabled/present |
| F6 remove all markers; Config{} | auto/absent | auto/absent | auto/absent |

F3–F6 await complete Config replacement→POST /api/location/reload204→GETs.
F3 name AV Alibaba. No models/auth/ADC/IAM/credential-file APIs.

AV05–06: public operation details supplied separately. Parse own TS before execution;
private lo-only namespace and fresh preflight. Component child120s, server child240s
only after componentPASS, separate /tmp roots/clean env; each scope close10s, actual
process/listener/root cleanup. Save actuals before checks; labelled comparisons and
first-failure STOP; cleanup diagnostics separate. Source/expected tests are K,
actual execution N. Other plugin predicates remain K. Scope is bounded eligibility,
not credential validity/remote readiness/whole r02/M0.32. Final verdict by message.

## Analyst v1.3 — same AV01–06, attempt3

Preserve unsuccessful2; zero Original children executed. Mandatory
[public operation v1.3](rust-m0r2-provider-activation-test-operation-v1.3.md)
clarifies valid lo local/broadcast routes, first-failure ownership, full root-finally,
post-exit actual timestamp validation, bounded waits, named prerequisite errors and
own helper signature consistency. Per-phase fresh reads/schema/child TCP probe already
exist; do not rebuild them. Expected matrices/source rules unchanged. Reservation3
precedes edits; affected parse-only gates precede one sequential target. First failure STOP.

AV05: mandatory component pipe-order clarification appended to public operation v1.3;
server unchanged.
