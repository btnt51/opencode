# DeepInfra/DeepSeek — implementation brief v1

Analyst original_plan_contract. Independent M0.32.r01.provider-deepinfra.config-coverage and
M0.32.r01.provider-deepseek.config-coverage,attempt2/14 each,DD01–06 separately. Coordinator
docs/data only specs/rust-m0r2-deep-config-*,matching evidence,2owncounters/leaves/7notices.
Production NONE. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve13profiles/11guards/
193parents43/58/92,M030/65,matrix968/1/969. First failure ends affected attempt,sharedsetup both.
No imports/evaluation/config/effects/actualenv/credentials/.aws/recordings/network/models/apps/tests.

DD01: Both LanguageModelOptions,not Config:apiKey/auth/baseURL/headers/generation/providerOptions/
http. Settings apiKey/baseURL/headers/body +OpenAI options/openkeys. Exact types/dispositions
required. Reuse Mantle reference1 /groups/0/fields/OpenAIOptions,/groups/0/fields/option_shapes;
Alibaba field-index3 /nested_public_shapes. Direct credential alternatives vs Settings string
apiKey/openkeys distinguished. Baseten reference2 reusable cards only where sources match.

DD02: Both rawroute/routes,configure/provider/model. Provider/metadata deepinfra or deepseek;
route deepinfra-chat or deepseek-chat,protocol openai-chat,path /chat/completions,ID retained.
DeepInfra default https://api.deepinfra.com/v1/openai;supplied string strips trailingslashes,
then appends /openai unless case-sensitive suffix already /openai. Empty/slash-only→relative
/openai,retained at model construction,no requestsuccess. Include canonical/trailing/case/
empty cases. DeepSeek default https://api.deepseek.com/v1,suppliedbase nullishly retained.
Empty factory then model guard ProviderConfigurationError/tag ProviderConfiguration/provider
deepseek/message "Route.model(deepseek-chat) requires an endpoint baseURL — configure it on the route first".
Raw routes retain defaultbases/Auth.none;configured factories install bearer. Do not transfer
configured compatibility to raw routes.

DD03: Configured DeepInfra compatibility maxTokensField=max_tokens,reasoningField=reasoning_content,
supportsStore=false,supportsPromptCacheKey=true. DeepSeek only maxTokensField=max_tokens,
supportsStore=false;unspecified fields are not false. Neither GPT5 helper nor automatic store/
reasoning/include/verbosity defaults. Descriptor projections,not observed protocol lowering.

DD04: configure defaults{}. Directrest before fixed endpoint/auth;extra provider/id/
providerMetadataKey/transport/compact may affect descriptor,endpoint/auth fixed. Preserve
metadatafallback/provider and compact own-presence semantics. Settings peels apiKey/baseURL/
body/headers;rest only options. Direct generation.temperature0 vs Settings {generation,
http.old,providerOptions.marker,body.new}:new HTTPbody,three nestedoptions,no generation or
oldHTTP default. Headers copied/defaults/HTTP. Explicit auth wins;else lazy option failure
fallback DEEPINFRA_API_KEY or DEEPSEEK_API_KEY,bearer. Empty/undefined mayfall back;configure
constructs strategy/defaults without credential loads.

DD05: Global @ai-sdk/deepinfra→native deepinfra. Contextdeepseek @ai-sdk/openai-compatible→
native deepseek. No located dedicated builtinplugin;genericingestion/loading still conditional,
not absent,dynamicplugins not excluded. Reuse Core config/model/template/filter and rewrite
proof:remove headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/compatibility,
translated headers/body before existingtarget overlays. Catalog/auth/runtime downstream.

DD06: Independent public QA/semantic source review,EVERY diffhunk and seven-file proofs,
not equal counts. Sourceconfig components only;fullr01/M0.32/runtime stayopen. No mandatory
runtime gap identified. Sourceclosure providers,commonroute/auth/endpoint/options,Corealiases/
pluginregistry/genericchain. Preserve histories/budgets across worktrees.
