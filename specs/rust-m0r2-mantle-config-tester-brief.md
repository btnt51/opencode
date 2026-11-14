# Amazon Bedrock Mantle — public tester brief v1

Task M0.32.r01.provider-amazon-bedrock-mantle.config-coverage,attempt1/14. Plan first;
await READY/exact public allowlist. Documentary standard read/hash only. No raw source,
helpers/programs/validators/imports/config/API/effects, actual env/credentials/.aws,
recordings/AWS/network/models/tests or edits. First failedcheck STOP/report.

AMR01: namespace AmazonBedrockMantle distinct from Converse, providerID amazon-bedrock.
Config exact fields apiKey/auth/baseURL/credentials/profile/region/headers/generation/
providerOptions/http. Settings apiKey/auth/baseURL/credentials/profile/region/topP/headers/
body plus OpenAI options/open string keys. Exact options, all optional:
store boolean; metadata stringrecord; safetyIdentifier string; streamOptions
{includeObfuscation?:boolean}; topLogprobs integer0–20; reasoningEffort string;
reasoningSummary auto|concise|detailed; include stringarray; textVerbosity/serviceTier
string; truncation auto|disabled; allowedTools {toolNames:string[],mode?:auto|none|required};
maxToolCalls integer; parallelToolCalls boolean; contextManagement array of
{type:compaction,compactThreshold?:positive integer}. Require public nested type pointers.
Credentials require region/accessKeyId/secretAccessKey strings,optional sessionToken.
Generation fields maxTokens/temperature/topP/topK/frequencyPenalty/presencePenalty/seed/stop;
HTTP body/headers/query. No actual validation performed.

AMR02: native default model selects Responses, including openai.gpt-oss-120b.
Responses: bedrock-mantle-responses/open-responses,/responses,HTTP. Chat:
bedrock-mantle-chat/openai-chat,/chat/completions. Metadata mantle; modelID unchanged.
Region nullish explicit→credentials.region→hypothetical AWS_REGION→AWS_DEFAULT_REGION→
us-east-1. Default base https://bedrock-mantle.<region>.api.aws/v1;override wins.
Empty base yields ProviderConfigurationError,tag ProviderConfiguration,provider amazon-bedrock,
message "Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first".
Core generic selection is separate: case-sensitive gpt-oss→/chat; other defined IDs→
/responses;undefined→generic wrapper. Explicit wrappers remain explicit.

AMR03: ordinary Responses store:false/include:["reasoning.encrypted_content"],Chat
store:false. GPT-5.2 adds reasoningEffort medium/reasoningSummary auto/include encrypted;
gpt-5-chat/gpt-5-pro excluded. Matching is case-insensitive. No automatic textVerbosity.
Explicit store:true/include:[] overrides. Settings input
{topP:0,generation:{temperature:1},http:{body:{old:1}},providerOptions:{x:1},body:{new:1}}
projects generation default {topP:0},HTTP body {new:1},generated options containing
nested generation/http/providerOptions. Those nested values do not become defaults.
Open marker keys likewise go into options. Excluded option-input keys exactly
apiKey/auth/baseURL/body/credentials/headers/profile/region/topP;headers/body copied.
Direct Config extras endpoint/provider/id/providerMetadataKey/transport/compact can
change descriptors after initial setup; equivalent Settings values remain options only.
Auth/location are not Config-rest overrides. Require provider-metadata fallback and
compact absent/present undefined symbolic cases; no callback execution.

AMR04: automatic defined option token→defined ambient bearer→static credentials→default
chain. Empty selected bearer gives later missing load,not SigV4 fallback. Sigv4 ignores
ambient bearer; defined apiKey+sigv4 expects "Amazon Bedrock Mantle SigV4 auth does not accept apiKey";
bearer with neither token expects "Amazon Bedrock Mantle bearer auth requires apiKey".
Both ProviderConfigurationError/tag ProviderConfiguration/provider amazon-bedrock.
Signing service bedrock-mantle,name Bedrock Mantle. Distinguish eager region/token
selection/provider constant from deferred credentials/signing/fresh default chain.
No actual credential or signature/request observation.

AMR05: require exact shared plugin/template/decoder/common/BEDROCK removal pointers and
conditional existing-provider/model limits. Converse-only removals/reasoning body generation
are absent; extraBody survives,existing target body wins. Native/legacy Mantle mappings and
model selectors require cards; flat public source module is not implicitly a Core alias.
No final registry activation/catalog/credential availability claim. Same target/variant
overlay behavior as shared accepted source contract.

AMR06: preserve prior profiles/guards and counts43/58/92,M030/65,matrix968/1/969.
All new outcomes K, not observed N. Accept only this source-config component.
