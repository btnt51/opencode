# M0.27 public corpus and fixture annex v1.0.4

Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Namespace paths owned mappings; actual HOME string preserved, contents private. Supplied immutable P, bunfig, tsconfig and module links installed before preflights in every actual cwd.

D01 fresh namespace `/sandbox/cwd`, no config/service. Exact unknown-child streams pending capture; no bare-debug replay.

F01/F02 cwd `/sandbox/cwd`; `OPENCODE_CONFIG_DIR`, `OPENCODE_CONFIG`, `OPENCODE_CONFIG_CONTENT` absent; `XDG_CONFIG_HOME=/sandbox/xdg/config`; `OPENCODE_DISABLE_PROJECT_CONFIG=1`. `/sandbox/xdg/config/opencode/opencode.json`0600 exact UTF8+LF:
```json
{"username":"m027-xdg","agents":{"m027-xdg-agent":{"mode":"primary","description":"M027_XDG_AGENT"}}}
```
Other service-local/model runtime independently bound. No upward/project config. Activate genuine service, capture HTTP full config/agents before/after F01/F02; complete sorted arrays/defaults.

T01/T02 cwd `/sandbox/project/child`; `OPENCODE_CONFIG_DIR=/sandbox/config`; `OPENCODE_CONFIG_CONTENT`, `OPENCODE_DISABLE_PROJECT_CONFIG`, `OPENCODE_CONFIG_PROJECT_DISABLE` absent. T01 `OPENCODE_CONFIG` absent, `/sandbox/project/opencode.json`0600 UTF8+LF:
```json
{"agents":{"m027-upward":{"mode":"primary","description":"M027_UPWARD_AGENT"}}}
```
T02 `OPENCODE_CONFIG=/sandbox/explicit/m027.json`, file0600 UTF8+LF:
```json
{"agents":{"m027-explicit":{"mode":"primary","description":"M027_EXPLICIT_AGENT"}}}
```
No competing ID elsewhere. Global ROOTH registration/owned counting endpoint catalog only; freeze combined config/path/hash before apps. Activate cwd and verify metadata before root P--server. Same-frame title `Select agent`, ID and description as above; actual local `/agents` capability pending. Unexpected behavior requires paired clarification, never HTTP substitution.

Accepted scopes: state P01–P11 selectors/default; P12/P13 fallback/override; P03/P14 HOME/testhome; P15/P16/P17/P23 DB relative/absolute/memory/empty; P18–P22 channel DB flags+precedence. Invalidselector accepted:cli:debug-paths-invalid-name (class evidence retained; D02 tests the required literal). Bare debug reference D01/P01; clean/global/upward/explicit/inline reference P02/P03/E01/V01 and settled groups; full agents/redaction/substitution V01–V03/fixed21 assertions; startup S01–S20; roots exact A/B/H. New T01/T02 cover upward/explicit root; F01/F02 actual XDG loading. No config/channel/platform crossproduct claim.

Ref={path:absolute,sha256,bytes}; Identity={pid,start_identity}; FileRecord={path,present,type,mode,bytes_base64,sha256}.
Report={schema_version:1,task:M0.27,contract_version:1.0.2,baseline_commit:PIN,accepted_bindings:Ref,fixture:Ref,oracles:Ref,operations:[],captures:[],profiles:[],cleanup_audit:Ref,status:complete|incomplete}.
Fixed capture order D01,D02,F01,F02,T01,T02. Literal argv/cwd/envdelta, namespace identity, before/after files and lifecycle/streams; TUI actions/frame refs. HTTP actual request/partial response facts. Concrete fixture/oracle schemas supplied before GO.
Bindings include report/fixture/oracles/accepted_bindings/cleanup_audit Refs, host/namespace maps. Audit canonical payload {baseline_commit,operations,captures,profiles}, sort_keys compact UTF8+LF. Audit first, report ref next, bindings report ref last. Mandatory host generations independently sampled, physical cleanup and sampling limits. Exact new oracles after capability retain complete config/agents plus independent literal markers. No extra target captures or accepted-corpus replay authorized.

## Paired clarification v1.0.2 — DRES02/DRES06

Preserve literal selector `__invalid__`. Existing `m0r1-invalid` evidence covers the rejection class but cannot replace an explicitly listed literal. Add D02: `P debug paths __invalid__`, fresh namespace/cwd, no service/model calls. Natural exit1; Root freezes actual exact streams after capture, never derives them by string substitution. Final capture order D01,D02,F01,F02,T01,T02; six total. Report contract_version `1.0.2`; other scopes unchanged.

## Paired clarification v1.0.2 — explicit-server authentication

For T01/T02 client launches only, set `OPENCODE_PASSWORD=mcp-list-test-password`, matching the declared synthetic Basic credential (username `opencode`). Do not inherit other password overrides or publish Authorization values. Retain failed first T captures separately, never qualify them. Repeat only T01/T02; reuse completed D01/D02/F01/F02 without replay. Final report selects six observations and explicitly binds their attempts. Other criteria unchanged.

## Paired public contract correction v1.0.3 — route-specific bodies

This final route table supersedes blanket envelope wording above. `/api/integration`, `/api/plugin`, `/api/agent` return `{location:{directory,...},data:[...]}`. `/api/config` returns a FLAT ARRAY of complete configuration entries; profile before_http.config/after_http.config hold that array, with no location/data extraction. `/api/info` is flat typed health; `/api/session` returns `{data:[],cursor:{previous:null,next:null},...}`. Preserve the same encoded location query and synthetic authentication independently of response shape. Compare F config flat arrays with the independently frozen complete config expectation; verify before/after preservation. This corrects the public contract, not source runtime. Six captures remain unchanged, no replay. Brief version1.0.3; immutable report/capture/fixture contract_version1.0.2 remains valid and MUST NOT be rewritten.

## Paired amendment v1.0.4 — evidence and validator corrections

No production changes/new runtime/capture scope. Immutable artifact capture_version1.0.2 remains valid. Root owns evidence/docs; tester owns its single test file. Raw streams/private diagnostics/operators remain Q-private with opaque hash descriptors. Final public archive contains only sanitized leaf inputs/rendered frames. Earlier local checkpoint raw archive is removed from final tree; source isolation/history erasure is not claimed.

Validate EVERY profile.endpoint_requests entry: method/path strings, no POST and no completion/chat/responses model route. Aggregate completion_requests0 is insufficient.

For T bind result.argv to immutable prefix+capture.argv, result.cwd to capture/fixture cwd, result.namespace_pid to capture.process_identity.pid. Require menu frame before first quit action; compute completion bound minus first quit, not scalar alone. `capture.terminal_timing`:
```
timing_clock:"terminal_relative_monotonic",origin:0,absolute_origin:null,
menu_observed_elapsed_seconds,first_quit_elapsed_seconds,
completion_observed_elapsed_seconds,completion_semantics:string
```
Fields equal retained menu.elapsed_seconds, first quit_prefix.elapsed_seconds, result.elapsed_seconds respectively. They share terminal elapsed monotonic origin, never outer capture.started_monotonic. Completion is observed upper bound after wait/reap/drain, not exact kernel exit timestamp. Require menu<quit<=completion, completion-quit<=10, reported shutdown scalar consistent within0.01s; retain natural exit/reap/no fallback facts. Missing common-clock proof fails.

HTTP `request_metadata`:
```
{provenance:"derived_from_executed_operator",method,path,
 location:{directory},encoded_query,
 authentication:{scheme:"Basic",username:"opencode",credential_ref:"fixture.synthetic_password"},
 derivation:{operator_sha256,root_verified:true,attestation:Ref}}
```
`fixture.synthetic_password` names the existing synthetic service-local fixture password, not an additional secret/field. Query exactly urllib.parse.urlencode({"location[directory]":directory}). Authorization values not published. These are independently audited deterministic construction metadata from frozen executed operator and sampled controller code, NOT wire/header capture. Do not claim unknown wire facts. `observation_phase` before|after: supporting observations completed before first profile target starts, or start after last profile target completes. Every mandatory endpoint represented on both sides.

`request-derivation.json` is public Ref leaf: schema_version1/task M0.27/status pass/kind audited_deterministic_request_derivation/wire_capture:false/limitation/attempts[]. Attempt {attempt,operator:opaque private Ref,query_expression_verified:true,synthetic_basic_recipe_verified:true,url_path_expression_verified:true,agent_default_method:"GET",controllers:[{host,agent_sha256,request_application_verified:true}]}. Each request binds the corresponding profile attempt/operator SHA. Report audit.request_derivation and bindings.request_derivation reference this leaf. Never open its private operator refs.

Audit `launch_instances` records all seven actual namespace launches, including excluded T attempts:
```
{profile,attempt,selected,controller_host:{pid,start_identity},parent_host,
 pid_namespace,network_namespace,independent_observation_refs:[string],
 cleanup_evidence_refs:[string],independent_ownership_verified:true,absent:true}
```
Expected instance tuples: retained v101-r2:D01,D02,F,T01,T02 and retry v102-r1:T01,T02; selected exactly D01/D02/F from first plus T01/T02 from retry. Host generation unique per instance, in independent audit.processes nonrunning. References `host-generation:PID:START` bind that process. Selected instance PID namespace matches profile.namespace_id suffix; generation independently corroborated, parent_host retained. `launched_instance_count:7`; `distinct_namespace_id_count:3`, defined as distinct network_namespace inode IDs across instances. IDs can be recycled; preserve pid/network pairs, never merge lifetimes. Existing audit.namespaces lists the three distinct network IDs with absence proof; its ID set must equal instance network IDs. Each instance has its own corroboration, not just a nonempty namespace list.

Public archive index at report.public_archive and bindings.public_archive (Refs), also audit.public_archive: schema_version1/task M0.27/classification sanitized_public_projection/archive Ref/members[]/private_originals opaque Ref/private_originals_published:false/limitation. Members {name,sha256,bytes,kind}. Allow exactly manifest.json,oracles.json,accepted-bindings.json,independent-full-objects.json,T01-agent-menu.txt,T02-agent-menu.txt; actual tar regular-file entries exactly match. JSON bytes equal supplied corresponding public leaves; frame bytes equal corresponding rendered menu text+LF. No links/paths/extra/private members. Index/archive public files may be read; private_originals Ref stays opaque. Archive is acyclic because it contains only leaf inputs/menu text, not report/bindings/audit/index. Unrelated bindings repaired in semantic clones.

Required additional negatives via SAME validator: provider transcript POST at aggregate0; wrong T full argv/cwd/PID; menu after quit; completion later10s with false scalar; wrong query/auth recipe or HTTP chronology; missing launch instance/unconfirmed cleanup; actual forbidden private archive member with coherently repaired metadata/hashes. No source/private reads or application execution by tester.
