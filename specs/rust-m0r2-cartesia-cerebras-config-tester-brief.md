# Cartesia/Cerebras — public tester brief v1

Independent tasks M0.32.r01.provider-cartesia.config-coverage and
M0.32.r01.provider-cerebras.config-coverage,attempt2/14 each,CC01–06 separately. Plan first,
await READY/exact operation/allowlist. Bounded standard read/hash only,no rawsource/
implementation brief/helpers/scripts/introspection/imports/API/env/credentials/.aws/
recordings/network/models/application tests/edits. First failed check STOP affectedleaf;
shared setup both. All new assertions source K,N unobserved.

CC01: Cartesia Config apiKey/auth/baseURL/headers/http,no declared Settings/LLM facade.
Optional request options sampleRate:8000|16000|22050|24000|44100|48000;
bitRate:32000|64000|96000|128000|192000;encoding:pcm_s16le|pcm_f32le|pcm_mulaw|pcm_alaw;
generation_config:{volume?:number,emotion?:string};pronunciation_dict_id:string;openkeys.
Request options are not Config defaults. Cerebras LanguageModelOptions,not Config:
apiKey/auth/baseURL/headers/generation/providerOptions/http. Settings apiKey/baseURL/
headers/body +OpenAI options/openkeys:store/metadata/safetyIdentifier/streamOptions/
topLogprobs/reasoningEffort/reasoningSummary/include/textVerbosity/serviceTier/truncation/
allowedTools/maxToolCalls/parallelToolCalls/contextManagement. Require public credential types.
Exact Mantle reference1.json pointers /groups/0/fields/OpenAIOptions fields/declaration,
/groups/0/fields/option_shapes nested types. Alibaba field-index3.json /nested_public_shapes
Generation/HTTP;Generation maxTokens/temperature/topP/topK/frequencyPenalty/presencePenalty/
seed/stop;HTTP body/headers/query.

CC02: Cartesia speech fixture preserves ID/provider cartesia,route/protocol cartesia-speech,
base https://api.cartesia.ai. Explicit override wins;empty survives model construction.
Cartesia-Version2026-08-14;deployment override wins,then modelHTTP,then requestHTTP.
Symbolic request cases:generate/timestamps absent/format absent→/tts/bytes,MP3/44100Hz/
128000bit/s;stream or timestamps true→/tts/sse,default rawPCM/pcm_s16le/44100Hz. Deferred
projections only;voice/request-format validation downstream. Cerebras fixture preserves
provider/metadata cerebras,route cerebras-chat/protocol openai-chat,path /chat/completions,
base https://api.cerebras.ai/v1. Exact compatibility maxTokensField=max_tokens,
reasoningField=reasoning,supportsStore=false,supportsPromptCacheKey=true. Empty base
factory created;model error ProviderConfigurationError/tag ProviderConfiguration/provider
cerebras/message "Route.model(cerebras-chat) requires an endpoint baseURL — configure it
on the route first".

CC03: Both configure default{}. Cartesia ignores Config generation/providerOptions/provider/
id/endpoint extras;HTTP normalization at speech selection. Cerebras direct generation.
temperature0 is default. Settings {generation:{temperature:0},http:{body:{old:1}},
providerOptions:{marker:1},body:{new:1}}→HTTP new1;three nested generation/http/providerOptions
entries inside options,no generation temperature0/oldHTTP default. Headers populate
defaults/HTTP headers. Fixture and gpt-5.2 get no automatic store/reasoning/include/verbosity;
explicit options remain. Direct extra provider/id/metadata/transport/compact may alter
descriptors;endpoint/auth fixed;Settings counterparts only options.

CC04: Explicit auth wins;else lazy option→CARTESIA_API_KEY or CEREBRAS_API_KEY failurefallback,
bearer rendering. Empty/undefined may fall back;construction timing differs from deferred
credential loading. No actual credential load claimed.

CC05/06: @ai-sdk/cerebras→native cerebras module. Common removals headers/extraBody/
useCompletionUrls/appName/appUrl/api_keys/compatibility;existing target overlays win.
Matching Core plugin sets X-Cerebras-3rd-Party-Integration=opencode,retains other headers.
Cartesia undeclared LLM adapter is boundary,not import/runtime failure claim. Conditional
Core evidence only. Preserve9priorprofiles/11guards/history/193parents43/58/92,M030/65,
matrix968/1/969;independent QA/review,fullr01/M0.32/runtime remain open.
