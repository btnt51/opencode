# Amazon Bedrock config — implementation brief v1.2

Analyst original_plan_contract. Task M0.32.r01.provider-amazon-bedrock.config-coverage,
attempt2/14. Coordinator owns docs/data only: specs/rust-m0r2-bedrock-config-*, matching
evidence, own counter, one leaf/current notices. Production NONE. Pin baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Exclude separately inventoried Mantle.
Preserve11 unrelated guards,193parent statuses43/58/92,M030/65,matrix968/1/969.
No imports/config/module/effect evaluation, actual environment/credentials/recordings,
AWS/network/model/install calls or application tests. First failedcheck STOP/report.

ABR01: identity amazon-bedrock; native module @opencode/ai/providers/amazon-bedrock;
route/protocol bedrock-converse, metadata bedrock. Full fields: Config apiKey/auth/
credentials/profile/region/baseURL/headers/generation/providerOptions/http; Settings
apiKey/auth/baseURL/credentials/profile/region/topP + inherited headers/body/open strings.
Native credentials require region/accessKeyId/secretAccessKey; sessionToken optional.
Generation maxTokens/temperature/topP/topK/frequencyPenalty/presencePenalty/seed/stop;
HTTP body/headers/query; options open record. Reuse exact common public shape pointers.

ABR02: hypothetical nullish region precedence explicit→credentials.region→AWS_REGION→
AWS_DEFAULT_REGION→us-east-1; empty strings retained. Default baseURL
https://bedrock-runtime.<region>.amazonaws.com; explicit URL overrides. Empty URL causes
ProviderConfigurationError,tag ProviderConfiguration,provider amazon-bedrock,message
"Route.model(bedrock-converse) requires an endpoint baseURL — configure it on the route first".
Model ID unchanged; deferred validated body.modelId a:b/c encodes to a%3Ab%2Fc in
/model/<encoded>/converse-stream. No actual path/body execution.

ABR03: Config preserves defaults but controls provider/metadata/endpoint/auth; extra
untyped id/transport/compact can reach route slots, compact distinguishes presence.
Settings whitelists connection fields; topP→generation.topP, copied headers/body defaults.
Contrast input {region:"eu-west-1",topP:0,generation:{temperature:1},providerOptions:{marker:true},
http:{body:{old:true}},body:{new:true},headers:{"x-fixture":"yes"}} gives generation topP0,
new body, supplied headers; no temperature/marker/old defaults or arbitrary route slots.
Include direct Config defaults/merge card and reserved-field contrast.

ABR04: automatic auth selects defined option token, then defined AWS_BEARER_TOKEN_BEDROCK,
then static SigV4 credentials, else default chain. Empty defined token selects bearer,
then deferred missing-credential failure, no SigV4 fallback. Explicit bearer with neither
token throws ProviderConfigurationError "Amazon Bedrock bearer auth requires apiKey";
sigv4 plus defined apiKey throws "Amazon Bedrock SigV4 auth does not accept apiKey".
Sigv4 ignores ambient bearer and applies resolved region to signing credentials. Profile
only affects default chain. provider=configure() eagerly selects region/bearer under
hypothetical import-time bindings; configured bearer does not refresh on later binding
changes. Loading/signing deferred, fresh default chain each request. POST, application/json,
service bedrock are declared strategy, not observed signatures/error envelopes.

ABR05: conditional generic Core ingestion/model/URL-template proof; actual Bedrock plugin
region default, endpoint alias/deletion, activation-presence and bearer-only key method.
Auto activation: string profile or truthy AWS_PROFILE/AWS_ACCESS_KEY_ID/
AWS_WEB_IDENTITY_TOKEN_FILE/AWS_CONTAINER_CREDENTIALS_RELATIVE_URI/
AWS_CONTAINER_CREDENTIALS_FULL_URI. String region retained; otherwise AWS region/default/us-east-1.
Endpoint aliases only if baseURL not string, then endpoint removed. Native filters
chunkTimeout/compaction/fetch/timeout/transport. Legacy @ai-sdk/amazon-bedrock maps native.

Translation removals: COMMON headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/
compatibility; BEDROCK bearerToken/endpoint/credentials/credentialProvider/accessKeyId/
secretAccessKey/sessionToken; CONVERSE additionalModelRequestFields/reasoningConfig/
anthropicBeta/serviceTier. COMMON always; BEDROCK for prefixed native replacement;
CONVERSE only exact main native package + defined modelID. Native inputs also translated.
Decoder: optional string apiKey/baseURL/bearerToken/endpoint/region/accessKeyId/
secretAccessKey/sessionToken/serviceTier/appName/appUrl; auth bearer|sigv4, boolean
useCompletionUrls, headers/api_keys string records, extraBody unknown record,
anthropicBeta string array. Credentials require accessKeyId/secretAccessKey strings,
optional region/sessionToken. reasoningConfig optional type/display/maxReasoningEffort
strings,budgetTokens number. additionalModelRequestFields open record; lenient
anthropic_beta stringarray, output_config/reasoning unknown records. Invalid known
lenient fields→undefined; unknown rest retained. Publish actual declaration proof.

Body cards: additional marker1, effort high,budget64. Anthropic enabled thinking
{type:enabled,budget_tokens:64}+output_config.effort high; adaptive thinking
{type:adaptive,display:summarized}+same effort. Harmony reasoning_effort high; otherOpenAI
reasoning.effort high; other model reasoningConfig {type:enabled,budgetTokens:64,
maxReasoningEffort:high}; adaptive/absent type omitted for other model. Append beta
[old]+[new]; serviceTier priority→{type:priority}. No gratuitous empty body. Existing
headers/body and variants override translated values, recursively merging records.

ABR06: compact complete K profile, exact schemas/projections/source bindings, publicQA
PASS/reviewCLEAR before acceptance. Tests are unexecuted expectations. No provider
runtime/auth lifecycle/catalog/wire or full43-provider/M0.32 acceptance.

ABR05 v1.2: extraBody is replaced before target overlay when Converse generates a
nonempty body. Model amazon.nova + settings {extraBody:{raw:1},reasoningConfig:{maxReasoningEffort:"high"}}
projects {additionalModelRequestFields:{reasoningConfig:{maxReasoningEffort:"high"}}},
raw absent. With only extraBody {raw:1}, translated body remains {raw:1}. First input
plus target.body {raw:2,additionalModelRequestFields:{reasoningConfig:{maxReasoningEffort:"low"}}}
gives that target body, with raw2 and low effort. Plugin activation is a stage projection:
static credentials alone and AWS_SECRET_ACCESS_KEY alone do not satisfy its chain
predicate; string profile including "" does. Later generic ConfigProviderPlugin may
change activation; do not infer final registry availability.
