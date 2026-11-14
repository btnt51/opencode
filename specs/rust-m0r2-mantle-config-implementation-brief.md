# Amazon Bedrock Mantle — implementation brief v1

Analyst original_plan_contract. Task M0.32.r01.provider-amazon-bedrock-mantle.config-coverage,
attempt1/14. Coordinator docs/data only: specs/rust-m0r2-mantle-config-*, matching
evidence, own counter, one row/short notices. Production NONE. Pin baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve11guards/prior profiles and
193parent statuses43/58/92,M030/65,matrix968/1/969. No imports/config/effects/API,
actual env/credential/.aws/recording/AWS/network/model/test execution. First failure STOP.

AMR01: distinct inventory namespace AmazonBedrockMantle, same providerID amazon-bedrock
as Converse. Config fields apiKey/auth/baseURL/credentials/profile/region/headers/
generation/providerOptions/http. Settings apiKey/auth/baseURL/credentials/profile/region/
topP/headers/body plus OpenAI options/open string keys. Options (all optional): store,
metadata,safetyIdentifier,streamOptions,topLogprobs,reasoningEffort,reasoningSummary,
include,textVerbosity,serviceTier,truncation,allowedTools,maxToolCalls,parallelToolCalls,
contextManagement. Publish exact types/accepted nested pointers; native Credentials
region/accessKeyId/secretAccessKey required strings,sessionToken optional. Common
Generation/HTTP reuse only when matching actual same declarations.

AMR02: configure.model is responses; exported model is responsesModel, even gpt-oss.
Responses route bedrock-mantle-responses/protocol open-responses,path /responses,HTTP.
Chat bedrock-mantle-chat/openai-chat,path /chat/completions; metadata mantle. Model ID
unchanged. Region nullish explicit→credentials.region→hypothetical AWS_REGION→
AWS_DEFAULT_REGION→us-east-1. Base https://bedrock-mantle.<region>.api.aws/v1; explicit
baseURL wins. Empty endpoint error ProviderConfigurationError/tag ProviderConfiguration/
provider amazon-bedrock,message "Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first".
Core generic Mantle selector is separate: defined modelID case-sensitive gpt-oss→chat,
other defined→responses,undefined→generic wrapper; explicit wrappers remain explicit.

AMR03: ordinary Responses store:false/include:[reasoning.encrypted_content]; Chat
store:false. Eligible case-insensitive GPT-5 IDs add reasoningEffort medium,
reasoningSummary auto,include encrypted; exclude gpt-5-chat/gpt-5-pro. No auto
textVerbosity. Explicit providerOptions override defaults,include arrays replace.
Settings removes exactly apiKey/auth/baseURL/body/credentials/headers/profile/region/
topP, forwards EVERY remaining key only inside providerOptions. topP→generation.topP;
headers/body copied. Nested generation/http/providerOptions remain options, not defaults.
Example {topP:0,generation:{temperature:1},http:{body:{old:1}},providerOptions:{x:1},body:{new:1}}
gives generation topP0,HTTP new1,nested generation/http/providerOptions inside options.
Direct Config applies defaults-rest AFTER endpoint/auth setup: extra id/provider/
providerMetadataKey/endpoint/transport/compact can override descriptor. Auth/location
removed from rest. Include compact absent/present undefined and metadata-provider rules.

AMR04: shared Bedrock strategy only where matching. Signing service/name bedrock-mantle/
Bedrock Mantle. Eager errors: "Amazon Bedrock Mantle bearer auth requires apiKey" and
"Amazon Bedrock Mantle SigV4 auth does not accept apiKey",class ProviderConfigurationError,
tag ProviderConfiguration,provider amazon-bedrock. Automatic option→ambient bearer→
static credentials→default chain. Sigv4 ignores ambient bearer; resolved region replaces
credential signing region. Empty bearer gives deferred missing load,not SigV4 fallback.
Region/bearer selection eager at configuration/provider constant; loading/signing deferred,
fresh chain declared per request. No actual effects, signatures or rotations observed.

AMR05: actual shared Bedrock plugin and generic Core config/model/template path apply
conditionally. Reuse accepted public decoder/common/BEDROCK removal sets by exact pointers.
CONVERSE removals/body reasoning projection are OFF for Mantle; extraBody survives before
target-body overlay. Native/legacy aliases and model-dependent selectors need separate
cards; flat public source module is not automatically a Core alias. Existing target/variant
headers/body override translations. No final activation/catalog/credential availability.

AMR06: complete finite source-config component only after publicQA PASS/source reviewCLEAR.
No full provider/43-profile r01/M0.32 acceptance. Exact K expectations, field/nested types,
source pointers/limits required. Compact reference, reuse evidence rather than copy catalogs.
