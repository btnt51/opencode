# Amazon Bedrock config — public tester brief v1.2

Task M0.32.r01.provider-amazon-bedrock.config-coverage,attempt2/14. Documentary QA only.
Plan first; await READY and exact allowlist. Standard bounded reads/hashes, no raw
source/helpers, scripts/validators/imports, API/config/effect execution, actual environment/
credentials, AWS/network/models or edits. First failedcheck STOP/report.

ABR01: provider amazon-bedrock, module @opencode/ai/providers/amazon-bedrock,
route/protocol bedrock-converse, metadata bedrock. Mantle excluded. Exact Config fields:
apiKey/auth/credentials/profile/region/baseURL/headers/generation/providerOptions/http.
Settings named fields apiKey/auth/baseURL/credentials/profile/region/topP/headers/body,
plus open string keys. Native credentials require region/accessKeyId/secretAccessKey,
optional sessionToken. Generation maxTokens/temperature/topP/topK/frequencyPenalty/
presencePenalty/seed/stop; HTTP body/headers/query. Require nested public type pointers
and explicit disposition of all fields/open keys.

ABR02: hypothetical empty config/bindings→us-east-1; nullish region chain explicit→
credentials.region→AWS_REGION→AWS_DEFAULT_REGION→us-east-1. Empty strings retained.
Default URL https://bedrock-runtime.<region>.amazonaws.com, explicit URL overrides.
Empty URL model error: class ProviderConfigurationError,tag ProviderConfiguration,
provider amazon-bedrock,message "Route.model(bedrock-converse) requires an endpoint baseURL — configure it on the route first".
Model a:b/c unchanged; declared deferred path /model/a%3Ab%2Fc/converse-stream uses
encoded validated body model ID, no observed body/path execution.

ABR03: Settings input {region:"eu-west-1",topP:0,generation:{temperature:1},
providerOptions:{marker:true},http:{body:{old:true}},body:{new:true},headers:{"x-fixture":"yes"}}
gives generation {topP:0},HTTP body {new:true},supplied headers; no forwarded temperature,
marker or old body. Unknown/open keys and route controls ignored by whitelist. Direct
Config can preserve generation/options/http, but Bedrock controls provider/metadata/
endpoint/auth; compatible extra id/transport/compact can change route slots, with
compact absent vs present undefined distinct. Symbolic projections only.

ABR04: defined option→bearer; otherwise defined ambient bearer→bearer; absent bearer→
static SigV4 credentials, otherwise default chain. Empty defined bearer→deferred
missing-credential failure, not SigV4 fallback. Bearer without either token expects
ProviderConfigurationError/tag ProviderConfiguration/provider amazon-bedrock/message
"Amazon Bedrock bearer auth requires apiKey". Sigv4+defined apiKey expects same class/
tag/provider,message "Amazon Bedrock SigV4 auth does not accept apiKey".
Sigv4 ignores ambient bearer; resolved region overrides static signing region; profile
only affects default chain. Region/token selection eager at configure/provider constant;
changing hypothetical ambient bearer later does not refresh configured selection.
Credentials/default chain/signing deferred; default chain fresh each request. No real
credential/signature/request or application-error-envelope observation.

ABR05: legacy @ai-sdk/amazon-bedrock→native module. Bedrock Core plugin retains string
region (including empty), otherwise hypothetical AWS_REGION/AWS_DEFAULT_REGION/us-east-1;
endpoint aliases only if baseURL not string, endpoint always removed. Auto activation
can be enabled by string profile or truthy AWS_PROFILE/AWS_ACCESS_KEY_ID/
AWS_WEB_IDENTITY_TOKEN_FILE/AWS_CONTAINER_CREDENTIALS_RELATIVE_URI/
AWS_CONTAINER_CREDENTIALS_FULL_URI. Key method registers only AWS_BEARER_TOKEN_BEDROCK.
Native filter removes chunkTimeout/compaction/fetch/timeout/transport.

Exact removal sets: COMMON headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/
compatibility; BEDROCK bearerToken/endpoint/credentials/credentialProvider/accessKeyId/
secretAccessKey/sessionToken; CONVERSE additionalModelRequestFields/reasoningConfig/
anthropicBeta/serviceTier. COMMON translated settings; BEDROCK prefixed replacement;
CONVERSE additionally exact main native package+defined modelID. Matching native and
legacy inputs both transformed; Mantle excluded.
Decoder field shapes: optional strings apiKey/baseURL/bearerToken/endpoint/region/
accessKeyId/secretAccessKey/sessionToken/serviceTier/appName/appUrl; auth bearer|sigv4;
useCompletionUrls boolean; headers/api_keys stringrecords; extraBody unknownrecord;
anthropicBeta stringarray. Credentials require accessKeyId/secretAccessKey strings,
optional region/sessionToken. reasoningConfig optional type/display/maxReasoningEffort
strings,budgetTokens number. additionalModelRequestFields openrecord with known
anthropic_beta:stringarray,output_config/reasoning:unknownrecords. Invalid lenient known
values→undefined; unknown rest retained. {region:42,marker:"keep"} keeps marker, region undefined.

Body cards use additional marker1, effort high,budget64. Expected additional fields:
Anthropic enabled thinking {type:enabled,budget_tokens:64},output_config {effort:high};
adaptive thinking {type:adaptive,display:summarized},same output_config. Harmony
reasoning_effort high; otherOpenAI reasoning {effort:high}; other model reasoningConfig
{type:enabled,budgetTokens:64,maxReasoningEffort:high}; adaptive/absent type omitted.
Marker remains. Beta [old]+[new]→[old,new]; serviceTier priority→body {type:priority}.
Missing/empty projections add no gratuitous body. Existing headers/body/variants win:
headers x=translated,y=keep overlaid x=target→x=target,y=keep; nested body a1/b1 overlaid
b2→a1/b2. Require equivalent variant overlay behavior, conditional generic config
precedence and hypothetical URL success/unresolved error.

ABR06: all new results K/unobserved N; public QA and independent source review separate.
Only config component accepted, not runtime/auth lifecycle/catalog/wire/allproviders/M0.32.
Parent counts43/58/92,M030/65,matrix968/1/969 unchanged, prior evidence/guards preserved.

ABR05 v1.2: extraBody is replaced before target overlay when Converse generates a
nonempty body. Model amazon.nova + settings {extraBody:{raw:1},reasoningConfig:{maxReasoningEffort:"high"}}
projects {additionalModelRequestFields:{reasoningConfig:{maxReasoningEffort:"high"}}},
raw absent. With only extraBody {raw:1}, translated body remains {raw:1}. First input
plus target.body {raw:2,additionalModelRequestFields:{reasoningConfig:{maxReasoningEffort:"low"}}}
gives that target body, with raw2 and low effort. Plugin activation is a stage projection:
static credentials alone and AWS_SECRET_ACCESS_KEY alone do not satisfy its chain
predicate; string profile including "" does. Later generic ConfigProviderPlugin may
change activation; do not infer final registry availability.
