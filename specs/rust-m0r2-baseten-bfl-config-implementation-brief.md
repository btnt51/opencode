# Baseten/BFL — implementation brief v1.1

Analyst original_plan_contract. Independent tasks M0.32.r01.provider-baseten.config-coverage
and M0.32.r01.provider-black-forest-labs.config-coverage, attempt2/14 each. BBL01–06
apply separately. Coordinator docs/data only: specs/rust-m0r2-baseten-bfl-config-*, matching
evidence, two own counters/leaves and seven short notices. Production NONE. Pin
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve11guards/prior7profiles/193parents
43/58/92,M030/65,matrix968/1/969. First failure ends affected attempt, shared setup both.
No imports/evaluation/env/credentials/.aws/recordings/network/models/apps/tests.

BBL01: Baseten declares LanguageModelOptions, not Config: apiKey/auth/baseURL/headers/
generation/providerOptions/http. Settings apiKey/baseURL/headers/body plus OpenAI options/
openkeys. BFL Config apiKey/auth/baseURL/headers/http; no Settings/LLM model declared.
BFL request options safety_tolerance/prompt_upsampling/disable_pup/raw/guidance/steps,
optional/openkeys; distinguish from Config. Publish exact types/public declaration pointers.
Reuse Mantle reference1 /groups/0/fields/OpenAIOptions for fields/declaration and
/groups/0/fields/option_shapes for nested shapes. Alibaba field-index3 /nested_public_shapes
supplies Generation/HTTP shapes. Bind exact source identities.

BBL02: Baseten provider/metadata baseten, model selector, route baseten-chat/protocol
openai-chat/path /chat/completions, default https://inference.baseten.co/v1. Preserve ID.
Explicit base wins nullishly; empty survives configure, model construction throws
ProviderConfigurationError/tag ProviderConfiguration/provider baseten/message
"Route.model(baseten-chat) requires an endpoint baseURL — configure it on the route first".
BFL provider black-forest-labs,image selector,queued route/protocol bfl-images,base
https://api.bfl.ai; EU/US overrides https://api.eu.bfl.ai,https://api.us.bfl.ai.
Deferred start /v1/${request.model.id};status/result token.pollingURL verbatim. Empty base
survives model construction. No automatic model choice/catalog validation; URL/poll/download downstream.

BBL03: Baseten configure defaults{}; preserves direct defaults, no GPT5 helper/default
store/reasoning/include/verbosity injection. Extra provider/id/providerMetadataKey/transport/
compact may influence descriptors; endpoint/auth fixed AFTER defaults. Preserve metadata
fallback/provider and compact own-presence rules. Settings peels apiKey/baseURL/body/headers;
rest only providerOptions. Nested generation/http/providerOptions remain options. Include
contrast direct generation.temperature0 vs Settings body.new1/nested extras/no generation or
oldHTTP defaults. BFL only named Config fields; image selection normalizes HTTP. Declared
HTTP order deploymentheaders→modelHTTP→requestHTTP.

BBL04: Baseten explicit auth else lazy option→BASETEN_API_KEY failure fallback/bearer.
BFL explicit auth else lazy option→BFL_API_KEY failure fallback/raw x-key. Empty/undefined
permit fallback. Baseten configure constructs route/auth/defaults without credential load;
BFL defers model/auth/HTTP construction to image selection.

BBL05: Baseten context @ai-sdk/openai-compatible→@opencode/ai/providers/baseten. Common
removals headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/compatibility; translated
headers/body and existing-target precedence only where rewrite applies. Conditional generic
Core config/model/template/filter proof. BFL no located Core native LLM model/Settings adapter;
declaration boundary, not categorical import/runtime unavailable; generic loader fallback separate.

BBL06: independent documentary QA/source review required. No mandatory runtime gap identified
for these source-config components. Auth lifecycle/catalog/model selection/wire/media/runtime
and fullr01/M0.32 stay open. BFL model-dependent request capability validation is downstream.
