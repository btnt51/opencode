# Baseten/BFL — public tester brief v1.1

Independent tasks M0.32.r01.provider-baseten.config-coverage and
M0.32.r01.provider-black-forest-labs.config-coverage, attempt2/14 each, BBL01–06 separately.
Plan first, await READY/exact public operation/allowlist. Bounded standard read/hash only.
No rawsource/implementation briefs/helpers/scripts/introspection/imports/API/env/credentials/
.aws/recordings/network/models/application tests/edits. First failed check STOP affectedleaf;
shared setup affects both. All new assertions K, execution N unobserved.

BBL01: Baseten LanguageModelOptions, not Config: apiKey/auth/baseURL/headers/generation/
providerOptions/http. Settings apiKey/baseURL/headers/body plus OpenAI options/openkeys:
store/metadata/safetyIdentifier/streamOptions/topLogprobs/reasoningEffort/reasoningSummary/
include/textVerbosity/serviceTier/truncation/allowedTools/maxToolCalls/parallelToolCalls/
contextManagement. Expected public pointers in Mantle reference1.json:
/groups/0/fields/OpenAIOptions fields/declaration; /groups/0/fields/option_shapes nested
shapes, including streamOptions.includeObfuscation,allowedTools.toolNames/mode,compaction threshold.
Alibaba field-index3.json /nested_public_shapes has Generation/HTTP shapes. Generation
maxTokens/temperature/topP/topK/frequencyPenalty/presencePenalty/seed/stop; HTTP body/headers/query.
BFL Config apiKey/auth/baseURL/headers/http; no declared Settings/LLM model. Request options
safety_tolerance/guidance/steps:number,prompt_upsampling/disable_pup/raw:boolean; all optional
plus openkeys, not Config defaults. Require public credential alternatives/types.

BBL02: Baseten configure() uses{}. Model fixture preserves ID/provider baseten,route
baseten-chat/protocol openai-chat,path /chat/completions,base https://inference.baseten.co/v1.
Explicit base wins nullishly. Empty base factory created;model selection throws
ProviderConfigurationError/tag ProviderConfiguration/provider baseten/message
"Route.model(baseten-chat) requires an endpoint baseURL — configure it on the route first".
BFL image flux-2-pro preserves ID/provider black-forest-labs,queued route/protocol bfl-images.
Base https://api.bfl.ai; overrides https://api.eu.bfl.ai,https://api.us.bfl.ai retained.
Deferred start /v1/flux-2-pro;status/result token.pollingURL unchanged. Empty base survives
image model construction;no request success claim.

BBL03: Direct Baseten generation.temperature0 is route default. Settings input
{generation:{temperature:0},http:{body:{old:1}},providerOptions:{marker:1},body:{new:1}}
yields HTTP new1 and three nested generation/http/providerOptions entries inside options;
no generation temperature0/oldHTTP default. Headers populate defaults/HTTP headers.
Fixture and gpt-5.2 receive no automatic store/reasoning/include/verbosity;explicit options
remain. Direct extra provider/id/metadata/transport/compact may affect descriptors;
endpoint/auth fixed;Settings counterparts only options. BFL extra Config generation/
providerOptions/provider/id/endpoint do not flow into controls. Image selection normalizes
HTTP;declared order deploymentheaders→modelHTTP→requestHTTP.

BBL04: Baseten explicit auth or lazy option→BASETEN_API_KEY fallback/bearer. BFL explicit
auth or lazy option→BFL_API_KEY fallback/raw x-key. Empty/undefined may fall back. Distinguish
construction/selection timing from credential loading;no actual load claimed.

BBL05/06: Baseten context legacy @ai-sdk/openai-compatible→native baseten module. Common
removals headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/compatibility;existing
target headers/body win conflicts through recursive overlays. Require conditional Core
precedence/template/filter evidence. BFL undeclared LLM Settings adapter is boundary,not
import/runtime unavailability. Preserve7priorprofiles/11guards/history/counts43/58/92,
M030/65,matrix968/1/969. Independent QA/source review. Wider r01/M0.32 and runtime open.
