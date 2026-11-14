# Alibaba config coverage — implementation brief v1.3

Analyst original_plan_contract; task M0.32.r01.provider-alibaba.config-coverage,
attempt 3/14. Coordinator docs/data only; production NONE. Reuse nine accepted
Alibaba leaves. Seven finite groups: REGIONS, PRESENCE, API, DEFAULTS, SETTINGS,
AUTH-SELECTION, CORE-PRECEDENCE. No malformed-JavaScript census or new framework.

ACG01: reconcile every named field with accepted proof, compact K projection or
explicit downstream ownership. Config fields: region,workspaceID,baseURL,apiKey,auth,
headers,generation,providerOptions,http. At least region or baseURL; typed auth/apiKey
mutually exclusive. Defaults: headers,generation,providerOptions,http.
GenerationOptions: maxTokens,temperature,topP,topK,frequencyPenalty,presencePenalty,seed,stop.
HttpOptions: body,headers,query. Settings named connection fields:
region,workspaceID,baseURL,apiKey,headers,body; also API options/open string request keys.
Chat options: reasoningEffort,enableThinking,thinkingBudget,preserveThinking,clearThinking,
thinking,toolStream,parallelToolCalls,repetitionPenalty,responseFormat,enableSearch,searchOptions.
Messages: effort,thinking,outputConfig. Responses: reasoningEffort,enableThinking,store,
previousResponseId,conversation. Bind nested types to accepted public signatures/exposures
by exact ID/pointer, or publish necessary short public declarations without function bodies.
Open request keys do not imply wire/model support.

ACG02: cover six documented regions, four shared hosts, workspace formula and extensible
region strings. Reconcile absent/defined/empty region, workspaceID and baseURL. Empty
baseURL passes configuration placement but each model selector rejects falsy endpoint;
never inherit nonempty URL success. Preserve chat/model alias, API prefix/path differences,
messages version-header/requireSignature, responses omitted factory compatibility override.

ACG03: grouped exact projections include all shared hosts and Germany/Japan with no
shared fallback; missing/unmapped/empty location errors; empty workspace literal host;
explicit https://gateway.example/prefix unchanged across all three APIs.
Direct Config defaults input: {region:"ap-southeast-1",headers:{"x-fixture":"v"},
generation:{temperature:0},providerOptions:{marker:"direct"},
http:{body:{extension:true},headers:{"x-http":"v"},query:{q:"1"}}}.
Retain generation/providerOptions/body/query; HTTP headers contain both supplied entries.
Settings contrast input: {region:"ap-southeast-1",marker:"flat",providerOptions:{nested:1},
http:{body:{old:true}},body:{new:true}}. Provider-options projection:
{marker:"flat",providerOptions:{nested:1},http:{body:{old:true}}}; HTTP body {new:true}.
Omit body: no supplied HTTP default, not retained nested input http. Settings generation is both a generation default and a nested generated provider-option.
Settings http/providerOptions are overwritten separately; their original values remain
nested in generated providerOptions.
No wire support or observed object identity claimed.

ACG04: auth strategy is lazy: explicit correct auth, otherwise option → DASHSCOPE_API_KEY
→ ALIBABA_API_KEY on load failure. Missing/empty option permits fallback; any credential
load failure permits next candidate. Remote HTTP failures are not this fallback.
Prove actual ordered Config entries → registered generic config provider transform →
registry update → model/native Settings chain, separately from exported fold helper.
Low→high: wellknown/global/explicit/direct/project/content, then applicable model/variant
overlays. Conditional on existing/resolvable Alibaba record and preselected model/variant;
not catalog seeding/runtime. Prior config observations apply only to literal scopes.

ACG05: full seven-class coverage may establish Alibaba r01 config-contract completeness,
never the 43-provider template, whole provider or M0.32. Name any real unresolved config
class; catalog/availability, model selection, credentials/refresh, templates and request
lowering retain downstream owners. K only, N unobserved. No evaluation/imports, environment/
credentials/recordings, application tests, network/models/install.

ACG06: compact table/evidence; public QA PASS and read-only review CLEAR required.
Allowed specs/rust-m0r2-alibaba-config-coverage-*, matching evidence, own counter,
one leaf row/short notices. Preserve193 parent statuses43/58/92,M030/65,matrix968/1/969
and unrelated work. First failed check STOP/report; no retry within the same attempt.

ACG03 v1.3 root correction: Settings
{region:"ap-southeast-1",generation:{temperature:0},providerOptions:{nested:1},
http:{body:{old:true}},body:{new:true}} projects generation default {temperature:0},
HTTP body {new:true}, generated providerOptions
{generation:{temperature:0},providerOptions:{nested:1},http:{body:{old:true}}}.

Reserved-slot symbolic card: id="custom-route",provider="custom-provider",
providerMetadataKey="custom-metadata", transport=T,compact=C,auth=A,
endpoint={baseURL:"https://ignored.example",path:"/ignored"}; T/C/A denote compatible
public transport/compaction/auth definitions, never executed or represented as real secrets.
Direct AI descriptor takes supplied id/provider/metadata/transport/compact, auth=A;
factory identity remains alibaba, endpoint replaced by selected Alibaba API endpoint.
Original reserved values also remain nested in generated providerOptions.
Absent compact preserves the route value; present undefined clears it. Other ordinary
slots use nullish fallback. If provider changes and providerMetadataKey is omitted,
metadata key follows the supplied provider string. Ordinary rest keys may remain as
default-rest metadata/providerOptions but cannot replace protocol/body implementation.
These are symbolic source projections, not validated serialized config instances.

ACG04 v1.3: Core template preprocessing is required, separately from direct AI configure.
Hypothetical context providerID=alibaba,modelID=qwen3.8-max,baseURL=https://${HOST}/v1:
with supplied hypothetical HOST=fixture.example, expected URL https://fixture.example/v1;
without HOST, expected UnresolvedProviderVariablesError,
_tag SessionRunnerModel.UnresolvedProviderVariablesError,providerID alibaba,
modelID qwen3.8-max,variables ["HOST"],message
"Cannot initialize alibaba/qwen3.8-max: HOST is required to resolve the provider endpoint".
These are unexecuted K projections, never actual environment reads. Metadata fallback:
provider fixture-provider plus omitted metadataKey produces fixture-provider; explicit
non-nullish metadata wins; unchanged provider plus omission retains previous key.
