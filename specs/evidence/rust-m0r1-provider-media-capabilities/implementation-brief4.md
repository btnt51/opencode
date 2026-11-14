# M0.31.r05 — implementation brief v1

Analyst original_plan_contract; coordinator owns documentation/data only.
Attempt1/14. Preserve accepted r01–r04, budgets and guards. No application imports,
execution/network/model/install calls, production/tests changes or capture framework.

- CAP01: all197accepted AI keys/196modules,43provider namespaces/23media declarations.
  Wildcard-exposed helpers are public. Include provider/media-facing public r04
  integration contracts: provider loading/factories, provider/AISDK plugin interfaces,
  relevant SDK plugin registration/embedding. Explicitly disposition unrelated SDK
  session/client methods. Static TypeScript declaration/semantic signatures only;
  freeze exact entrypoint/source sets, no runtime object discovery.
- CAP02: IDs for exported functions/factories, project-declared public methods on
  classes/interfaces/returned public contracts, nested callable object/namespace
  members, declared protocol action slots including optional actions. Operational
  constructors such as Generation included; distinguish static/instance/interface/
  callback roles and optionality. Dependency/Object/Effect inherited methods are not
  recursively expanded. Types/properties/constants/schema/config/data constructors
  and namespace containers receive dispositions. Function type alias alone is a
  signature, not an invokable export. No callability inferred from names/config shape.
- CAP03: stable canonical IDs use logical package/module, declaration owner/member,
  role; e.g. cap:ai:generation#instance/Generation.cancel. No lines/hash/positions/
  generic instantiations. Preserve public exposures separately. Proven aliases point
  to same canonical ID; wrappers/distinct implementations remain distinct. Signature
  equality does not merge. Interface/implementation may link via implements.
  Overloads share one ID with multiple signatures.
- CAP04: every scoped public export/member is capability, alias/container, type/config/
  data or explicitly out-of-domain. Link43provider/23media IDs to operation sets.
  Protocol actions retain separate member paths. Follow explicit public type/interface
  refs cycle-safely, not unlimited recursive type expansion. Preserve signatures,
  generics/effect requirements/error types and K provenance. Dynamic/external target
  domains reference r04, not invented runtime operations.
- CAP05: compact canonical capability table, exposure/disposition index, shared
  signatures. Fields stable ID/public owner/path/role/signature ref/declaration
  identity/alias or implementation edges/applicability/limits. Reuse accepted hashes;
  no bodies/copied symbol bundles. Operation count is audited output. Exhaustive scoped
  accounting plus honest independent semantic samples. Ambiguous callability or
  unresolved required public member blocks acceptance; runtime unknowns remain limits.
- CAP06: public PASS/review CLEAR accepts r05 only; next r06. Wire/auth/runtime later
  M0.32–34. Matrix968/1/969,M029/65,parents42/58/93 unchanged. First failed check STOP.

Allowed docs/data prefix specs/rust-m0r1-provider-media-capabilities-*, matching
specs/evidence/rust-m0r1-provider-media-capabilities/, own counter/minimal checkpoint.
Never open protected native-instructions baseline-observations fixture.

## Analyst clarification v1.1 — finite integration roots/action roles

Core: provider.ts, aisdk.ts, aisdk-native.ts, plugin/provider.ts, plugin/sdk.ts and
all34plugin/provider/*.ts exported provider-facing values/contracts. Include factories/
loaders/AISDK methods/SDK registration/listing/setup callback slots. plugin.ts,
plugin/module.ts,v1/config/provider.ts provide provenance only.
Plugin: effect/promise provider.ts and aisdk.ts ProviderEditor/ProviderDomain/AISDKDomain
and declared contracts, including provider-specific inherited/interface/registration
callbacks. Index files exposure edges; Host resolve/load and source prepare/read/dispose
from r04; unrelated domains excluded.
Util: runtime import/resolve adapters, Npm acquisition/resolution/helper contracts; no
recursive external dependency methods.
SDK: opencode.ts,promise.ts,effect/opencode.ts create/layer/plugin registration,
InstanceOptions key/configure callback contracts and referenced host/instances signatures.
Returned session/workspace/event/client APIs and workerd façade explicitly excluded.

Roles: callable-operation (declared/concrete operational callable), callback-contract
(supplied slot, no concrete execution), effect-action (explicit lifecycle action stored
as Effect). Generation.Route status/result/optional cancel each has effect-action ID;
pollHint is separate callback-contract. Effect type alone does not establish action;
ordinary Effect/Layer/config retains dispositions. Same CAP01–06/attempt1 budget.

## Analyst clarification v1.2 — provider inheritance/schema construction

Inherited Promise ProviderDomain members are bounded to the provider sub-interface.
Each keeps its Promise-facing signature and links via adapts to the project-owned
ProviderApi declaration and declared Effect-to-Promise mapping, without runtime alias
identity or expansion of the whole client. Any unresolved provider signature is explicit.
Schema-owned make/inherited schema methods remain construction/schema dispositions;
explicit operational helpers retain IDs by contract, not by name. CAP02–04 unchanged.

## Analyst mapping clarification — publication v1.3, CAP04/CAP05

Public type-reference reachability is association, not direct operation membership.
Media direct slots by kind: Inline body.from/response.decode (2); Queued start.prepare/
start.body.from/start.decode/status.path/status.decode/result.path/result.decode/
cancel.path (8); Streamed body.from/frames/initial/step/finish (5). Optional prepare/
cancel retain declaration-specific applicability; contract presence is not implemented
or observed support. Noncallable metadata is not an action. Context helpers/returned
objects/referenced types are separate related-contract links. Providers distinguish
direct module/namespace exposure from returned/type contracts. Reuse IDs/signatures
only after source/scope checks; preserve unsuccessful attempt2 unchanged. No runtime
or broader inventory required. First actual failed check STOP/report.

## Analyst count clarification v1.4 — unchanged CAP01/CAP04

Media declaration counts are9queued +8stream +6inline =23. Action slots PER declaration
are queued8,stream5,inline2. These are different quantities. The mechanical check label
9queued8stream6inline describes declaration distribution; judge actual action_slots
against each row kind. Optionality/applicability remains separate. No requirement or
artifact-data change, runtime observation or retrospective FAIL cancellation.
