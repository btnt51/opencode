# Anthropic pair — public tester brief v1.2

Tasks M0.32.r01.provider-anthropic.config-coverage and
M0.32.r01.provider-anthropic-compatible.config-coverage,independent attempt1/14 and
ANT01–06 verdicts. Plan first,await READY/exact public allowlist. Standard bounded
read/hash only,no rawsource/helpers/programs/validators/imports/config/API/effects/
actual env/credentials/recordings/network/models/tests or edits. First failedcheck
STOP/report affectedprofile; sharedsetup failure affects both. All new results K.

ANT01: Native Config fields apiKey/auth/baseURL/headers/generation/providerOptions/http.
Compatible adds provider,requires baseURL. Native Settings apiKey/authToken/baseURL/
headers/body plus open protocolkeys; Compatible adds provider,requires baseURL. Typed
auth/key and key/token alternatives exclusive. Generation fields maxTokens/temperature/
topP/topK/frequencyPenalty/presencePenalty/seed/stop; HTTP body/headers/query.
Protocol fields contextManagement/thinking/effort/service_tier/serviceTier/metadata/
container/inference_geo/inferenceGeo/cache_control/cacheControl/output_config/outputConfig.
Require exact public nested schema pointers and these expected shapes,outer fields optional:
- thinking enabled has two declared forms, budgetTokens:number or budget_tokens:number; adaptive neither;
  disabled only type. Enabled/adaptive optional display string and
  block_binding.prefix_mismatch_behavior string.
- contextManagement edits array,type compact_20260112; optional trigger
  {type:input_tokens,value:integer≥50000},pauseAfterCompaction boolean,instructions string.
- effort/service aliases string; metadata {user_id?:string|null}; container string or
  {id?:string|null,skills?:record[]|null}; inference aliases string|null.
- cache aliases {type:ephemeral,ttl?:5m|1h}; output aliases
  {effort?:string|null,format?:null|{type:json_schema,schema:record}}.
Unknown options are not promised wire-supported; no validation execution.

ANT02: Native default provider anthropic/base https://api.anthropic.com/v1. Compatible
provider default anthropic-compatible; {provider:"fixture",baseURL:"https://fixture.example/v1"}
gives identity fixture. Both route/protocol anthropic-messages,model ID unchanged.
Declared path /messages?beta=true iff request model.provider anthropic,otherwise
/messages. Version header anthropic-version2023-06-01,not executed. Empty base on either
throws ProviderConfigurationError/tag ProviderConfiguration/message
"Anthropic-compatible providers require a baseURL",provider selected identity.
Missing Compatible base is an untyped specimen. Compatible configure
{provider:"",baseURL:"https://fixture.example/v1"} keeps factory ID ""; its model("fixture-model")
expects ordinary Error "Route.model(anthropic-messages) requires a provider".
Compatible provider anthropic selects beta path; native extra provider cannot override identity.

ANT03: Direct Config generation {temperature:0} stays generation default. Settings input
{generation:{temperature:0},http:{body:{old:1}},providerOptions:{marker:1},body:{new:1}}
(Compatible also baseURL:"https://fixture.example/v1") gives HTTP new1 and options with
three nested generation/http/providerOptions entries; no generation default temperature0
or old HTTP body. Headers copied to defaults/HTTP. Settings excludes only
apiKey/authToken/baseURL/body/headers,plus Compatible provider; all other keys become options.
Direct id/metadata/transport/compact can alter descriptor,endpoint cannot replace selected
base,native provider fixed. Same Settings extra names only options. Require compact
absent/present undefined and provider-metadata fallback. No factory-added thinking/effort;
protocol max_tokens32000/transition effort high labelled downstream only.

ANT04: Native option failure (empty/undefined included) permits ANTHROPIC_API_KEY fallback;
Compatible has no ambient fallback. Explicit auth wins. Settings authToken selects bearer,
empty token fails deferred without key fallback. Both defined key/token cause
ProviderConfigurationError/tag ProviderConfiguration/provider selected identity,exact
native message "Anthropic apiKey cannot be combined with authToken" or compatible
"Anthropic-compatible apiKey cannot be combined with authToken".
All ordinary Compatible auth/dispatch fixtures include baseURL:"https://fixture.example/v1".
Error ordering exception: Compatible {baseURL:"",apiKey:"fixture-key",authToken:"fixture-token"}
yields key/token conflict first; empty-base-only fixture omits conflicts.

ANT05: require exact conditional genericCore config/model/template/nativefilter proof.
Legacy @ai-sdk/anthropic maps native,not Compatible. Core non-key credentials map authToken
for both. Common legacy removals headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/
compatibility; translated headers/body overlaid by existing target values. Verify actual
applicability; Compatible direct module is not that alias or automatically rewritten.
No final catalog/credential/runtime availability claim.

ANT06: independently check both profiles/previous history/guards and unchanged counts
43/58/92,M030/65,matrix968/1/969. Accept source-config components only; allprovider/r01/
M0.32 and auth lifecycle/catalog/wire/runtime remain open. QA and source review separate.

ANT01 v1.2 clarification: enabled-thinking declares two input forms
{type:"enabled",budgetTokens:number,...optionalThinkingFields} and
{type:"enabled",budget_tokens:number,...optionalThinkingFields}. No strict XOR,
rejection/priority when both aliases supplied, or unknown-key rejection is established
by those declarations. Collision/decoder behavior belongs to protocol validation/lowering,
not this source-config acceptance. Auth/key and key/token never-alternatives and eager
Settings conflict guard remain separate, mandatory contracts.
