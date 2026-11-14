# M0.31.r05 — implementation brief v2

Analyst original_plan_contract. Reserve attempt5 before corrections. Preserve attempts1–4
and frozen publications/diagnoses. Coordinator owns docs/data only. No Original imports/
execution/network/models/install, production/tests changes or capture framework.

- CAP01: frozen257roots (196AI+61integration), bounded public-interface references;
  197AIkeys/43providers/23media. No unrelated SDK/client/dependency machinery expansion.
- CAP02: separately classify callable operations, callback contracts, Effect actions
  and Stream actions. Noncallable public values may be operational. Perform finite
  semantic candidate audit of public values/project-owned members whose types contain
  Effect/Stream, including aliases, optional/unions, inline literals and inferred
  declarations. Every candidate gets ID or explicit disposition. Public purpose, not
  name/type alone, determines action. No replacement whitelist.
  Execution/acquisition/consumption/acknowledgement/wait/release/cleanup values are
  candidates. Effect/Stream input data, Layer/config, callback return types and private
  implementation records are not automatically operations. Schema-owned construction
  remains dispositioned; operational constructors/helpers remain included.
- CAP03: stable logical module/owner/member/role IDs, exposure aliases, signatures,
  optionality/provenance. Four roles distinct; aliases do not duplicate behavior IDs.
  Interface/implementation or related-type links do not establish runtime identity/
  support. Reuse frozen graph only after source/scope reconciliation. Publish complete
  compact candidate/disposition audit plus capability/exposure/signature references;
  no bodies/copied source catalogs.
- CAP04: provider direct module/namespace exposures separate from returned/related
  contracts. Media direct slots Inline2:body.from,response.decode; Queued8:start.prepare,
  start.body.from,start.decode,status.path/decode,result.path/decode,cancel.path;
  Streamed5:body.from,frames,initial,step,finish. Preserve optional prepare/cancel
  declaration applicability. Context/type-reachable operations separate. Media
  declaration counts9queued/8stream/6inline are not per-declaration action counts.
- CAP05: exhaustive frozen-domain exposure/candidate accounting, source identities,
  reasoned dispositions and membership checks. Include transport consumption/ack/close,
  credential loading, testing-gate actions, registration disposal and Generation.
  No predetermined final action count. Public QA sees sanitized candidate/action
  inventory and meaningful exclusions; reviewer verifies public declaration completeness.
  Missing operational values fail. No source-derived actual execution claims.
- CAP06: PASS/reviewCLEAR r05only,next r06. Matrix968/1/969,M029/65,parents42/58/93
  unchanged. Existing prefix/counter/checkpoint ownership and first-failed-check STOP.

Write prefix specs/rust-m0r1-provider-media-capabilities-*, matching evidence directory;
own counter/minimal checkpoint only. Never open protected native-instructions fixture.

## Analyst clarification v2.1 — callable slots and anonymous input signatures

A function type belonging to a named public callable member requires that member's
capability ID, even when represented as a separate signature. Anonymous callback
parameters need no independent capability ID when the complete contract remains in
the enclosing public signature: disposition input_callback_signature_not_independent_operation
links to that owner/signature. Independently named public callback properties retain
callback-contract IDs. Callback-return Effect/Stream values are not standalone actions.
