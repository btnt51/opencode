# Alibaba config coverage — public tester brief v1.3

Task M0.32.r01.provider-alibaba.config-coverage, attempt 3/14. Documentary QA only.
Plan first, await READY/exact allowlist. Standard manual reads/hashes; no raw source,
helpers, imports/config evaluation, environment/credentials, recordings, network/models,
application tests, validator programs or edits. First failed check STOP/report.

ACG01: require REGIONS/PRESENCE/API/DEFAULTS/SETTINGS/AUTH-SELECTION/CORE-PRECEDENCE.
Every named field has a role, proof/disposition; nested shapes use exact public
schema/signature references or published declarations. Required field sets:

| Domain | Fields |
| --- | --- |
| Config | region,workspaceID,baseURL,apiKey,auth,headers,generation,providerOptions,http |
| Defaults | headers,generation,providerOptions,http |
| GenerationOptions | maxTokens,temperature,topP,topK,frequencyPenalty,presencePenalty,seed,stop |
| HttpOptions | body,headers,query |
| Settings named connection fields | region,workspaceID,baseURL,apiKey,headers,body |
| Chat options | reasoningEffort,enableThinking,thinkingBudget,preserveThinking,clearThinking,thinking,toolStream,parallelToolCalls,repetitionPenalty,responseFormat,enableSearch,searchOptions |
| Messages options | effort,thinking,outputConfig |
| Responses options | reasoningEffort,enableThinking,store,previousResponseId,conversation |

Settings also has open string request keys; this domain is not finitely enumerable.
Config requires region or baseURL; typed auth and apiKey are mutually exclusive.
Forwarding a request key does not prove service/wire support.

ACG02: shared hosts are ap-southeast-1→dashscope-intl.aliyuncs.com,
cn-beijing→dashscope.aliyuncs.com,cn-hongkong→cn-hongkong.dashscope.aliyuncs.com,
us-east-1→dashscope-us.aliyuncs.com. eu-central-1/ap-northeast-1 have no shared fallback.
Defined workspace gives {workspaceID}.{region}.maas.aliyuncs.com, including literal
empty workspace. Without workspace/baseURL, unmapped/empty region gives placement error;
absent region/baseURL gives missing-location error. Explicit nonempty baseURL wins.
Empty baseURL passes configure placement, but model creation expects class
ProviderConfigurationError,tag ProviderConfiguration,provider alibaba,message
`Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first`.

ACG03: chat/model alias→alibaba-chat,/compatible-mode/v1,/chat/completions;
messages→alibaba-messages,/apps/anthropic/v1,/messages;
responses→alibaba-responses,/compatible-mode/v1,/responses.
https://gateway.example/prefix remains unchanged for all three APIs. Messages declares
anthropic-version:2023-06-01 and requireSignature:false; Responses supplies no factory
compatibility override (no final-runtime absence claim).
Direct Config input: {region:"ap-southeast-1",headers:{"x-fixture":"v"},generation:{temperature:0},
providerOptions:{marker:"direct"},http:{body:{extension:true},headers:{"x-http":"v"},query:{q:"1"}}}.
Expected defaults retain generation/providerOptions/body/query; HTTP headers contain
both x-fixture and x-http. Settings input: {region:"ap-southeast-1",marker:"flat",
providerOptions:{nested:1},http:{body:{old:true}},body:{new:true}}.
Expected provider-options {marker:"flat",providerOptions:{nested:1},http:{body:{old:true}}};
HTTP body {new:true}. Omitting body supplies no HTTP default. These are unexecuted
projections, not wire/object-identity results. Settings generation also retains generation-default semantics while being included
in generated providerOptions. http/providerOptions themselves are overwritten separately.

ACG04: symbolic lazy auth cases: explicit auth selects it; otherwise successful nonempty
option selects option; undefined/empty/failed option permits DASHSCOPE; failed DASHSCOPE
then successful ALIBABA selects ALIBABA; all failures establish no successful credential.
No actual credential/environment load. Remote HTTP failure is not a claimed fallback.
Core ordering: wellknown→global→explicit→direct→project→content, then applicable model/
selected-variant overlays. Require actual configuration-to-registry linkage, not only
fold helper. Conditional source contract, not active Alibaba catalog/registry execution.

ACG05–06: missing mandatory config proof blocks completeness. Source-complete Alibaba
r01 does not accept other providers, whole provider, auth/model/runtime work or M0.32.
K vs observed execution must remain explicit. Existing parent counts43/58/92,M030/65,
matrix968/1/969 unchanged. Independent reviewer CLEAR remains separate.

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
