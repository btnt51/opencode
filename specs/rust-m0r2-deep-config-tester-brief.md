# DeepInfra/DeepSeek — public tester brief v1

Independent tasks M0.32.r01.provider-deepinfra.config-coverage and
M0.32.r01.provider-deepseek.config-coverage,attempt2/14 each,DD01–06 separately. Planfirst,
await READY/exact public operation/allowlist. Bounded read/hash only;no rawsource/implementation
brief/helpers/scripts/introspection/imports/API/env/credentials/.aws/recordings/network/models/
apps/tests/edits. First failure STOP affectedleaf,sharedsetup both. SourceK,N unobserved.

DD01: Both LanguageModelOptions,not Config:apiKey/auth/baseURL/headers/generation/providerOptions/
http. Settings apiKey/baseURL/headers/body +OpenAI options/openkeys:store/metadata/
safetyIdentifier/streamOptions/topLogprobs/reasoningEffort/reasoningSummary/include/textVerbosity/
serviceTier/truncation/allowedTools/maxToolCalls/parallelToolCalls/contextManagement.
Exact Mantle reference1 /groups/0/fields/OpenAIOptions,/groups/0/fields/option_shapes;Alibaba
field-index3 /nested_public_shapes. Generation maxTokens/temperature/topP/topK/frequencyPenalty/
presencePenalty/seed/stop;HTTP body/headers/query. Require direct credential alternatives vs
Settings stringapiKey/openkey distinctions. Exact public paths bound in operation.

DD02: Raw routes defaultbase/no-op auth;configured factories use own bearer. ID retained,
provider/metadata deepinfra or deepseek,route deepinfra-chat or deepseek-chat,protocol openai-chat,
path /chat/completions. DeepInfra expected configured bases:
omitted→https://api.deepinfra.com/v1/openai;
https://fixture.example/v1///→https://fixture.example/v1/openai;
https://fixture.example/openai///→https://fixture.example/openai;
https://fixture.example/OpenAI/→https://fixture.example/OpenAI/openai;
empty or slash-only→/openai. Relative /openai passes model construction,no successfulrequestclaim.
DeepSeek omitted→https://api.deepseek.com/v1,suppliednonempty→unchanged;empty config factory
then model ProviderConfigurationError/tag ProviderConfiguration/provider deepseek/message
"Route.model(deepseek-chat) requires an endpoint baseURL — configure it on the route first".

DD03: Configured DeepInfra compatibility maxTokensField=max_tokens,reasoningField=reasoning_content,
supportsStore=false,supportsPromptCacheKey=true. DeepSeek specifies only maxTokensField=max_tokens,
supportsStore=false;do not infer other falseflags or transfer overrides to rawroute usage.
Fixture and gpt-5.2 receive no automatic GPT5 provider defaults.

DD04: Direct generation.temperature0 is default. Settings {generation:{temperature:0},
http:{body:{old:1}},providerOptions:{marker:1},body:{new:1}}→HTTPbodynew1 and three nested
entries inside options,no generation temperature0/oldHTTPdefault. Headers populate defaults/
HTTP. Direct extra provider/id/metadata/transport/compact mayaffect descriptors,endpoint/auth
fixed;Settings counterparts only options. Explicit auth wins;else lazy option failurefallback
DEEPINFRA_API_KEY or DEEPSEEK_API_KEY,bearer. Empty/undefined mayfall back;no credential load.

DD05/06: GlobalDeepInfra alias vs contextualDeepSeek alias. Conditionalgeneric Core config/
model/template/filter;no dedicatedplugin does not mean no loading. Common removals headers/
extraBody/useCompletionUrls/appName/appUrl/api_keys/compatibility;existingtarget overlays win.
EVERY public diffhunk and seven-file proofs,independent verdicts. Preserve13profiles/11guards/
history/193parents43/58/92,M030/65,matrix968/1/969. Fullr01/M0.32/runtime stayopen.
