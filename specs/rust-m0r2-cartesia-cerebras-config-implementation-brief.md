# Cartesia/Cerebras — implementation brief v1

Analyst original_plan_contract. Independent tasks M0.32.r01.provider-cartesia.config-coverage
and M0.32.r01.provider-cerebras.config-coverage, attempt2/14 each, CC01–06 separately.
Coordinator docs/data only specs/rust-m0r2-cartesia-cerebras-config-*,matching evidence,
2owncounters/leaves/7notices. Production NONE. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Preserve9profiles/11guards/193parents43/58/92,M030/65,matrix968/1/969. First failure ends
affected attempt,shared setup both. No imports/config/effects/env/credentials/.aws/
recordings/network/models/apps/tests. Independent documentary QA/semantic source review.

CC01: Cartesia Config apiKey/auth/baseURL/headers/http,no Settings/LLM facade. Request
speech options sampleRate/bitRate/encoding/generation_config/pronunciation_dict_id,
optional/openkeys; publish exact nested types. Cerebras LanguageModelOptions,not Config:
apiKey/auth/baseURL/headers/generation/providerOptions/http. Settings apiKey/baseURL/
headers/body +OpenAI options/openkeys. Reuse Mantle reference1 /groups/0/fields/OpenAIOptions
for fields/declaration,/groups/0/fields/option_shapes for nested types; Alibaba field-index3
/nested_public_shapes Generation/HTTP. Exact declarations/source identities required.

CC02: Cartesia provider cartesia,speech selector,stream route/protocol cartesia-speech,
base https://api.cartesia.ai,ID retained. Explicit base wins nullishly;empty retained at
model construction without LLM guard. Cartesia-Version2026-08-14;deployment override wins,
then model/requestHTTP. Deferred path /tts/sse iff mode stream or timestamps true,else
/tts/bytes. Request-only defaults bytes MP3/44100Hz/128000bit/s; SSE rawPCM/pcm_s16le/44100Hz.
No executed speech/model validation. Cerebras provider/metadata cerebras,route cerebras-chat/
protocol openai-chat,path /chat/completions,base https://api.cerebras.ai/v1,ID retained.
Compatibility maxTokensField=max_tokens,reasoningField=reasoning,supportsStore=false,
supportsPromptCacheKey=true. Empty base factory then model error ProviderConfigurationError/
tag ProviderConfiguration/provider cerebras/message "Route.model(cerebras-chat) requires
an endpoint baseURL — configure it on the route first".

CC03: Both configure default{}. Cartesia named fields only; speech selection constructs
auth/base/HttpOptions.make. Cerebras direct route defaults preserved;no GPT5 helper or
store/reasoning/include/verbosity injection. Extra provider/id/providerMetadataKey/transport/
compact may affect descriptors;endpoint/auth fixed AFTER defaults. Preserve metadata
fallback/provider and compact own-presence. Settings removes apiKey/baseURL/body/headers;
rest only providerOptions. Contrast direct generation.temperature0 vs Settings body.new1
with nested generation/http/providerOptions/no generation or oldHTTP defaults.

CC04: Explicit auth else lazy option→CARTESIA_API_KEY or CEREBRAS_API_KEY failurefallback,
bearer rendering;empty/undefined permit fallback. Cerebras constructs strategy/defaults
at configure,Cartesia at speech selection;credential loading deferred,not observed.

CC05: @ai-sdk/cerebras→@opencode/ai/providers/cerebras. Common rewrite removals/header/
extraBody translation and conditional generic Core ingestion/model/template/filter proof.
Actual CerebrasPlugin exact nativepackage match sets/overwrites provider header
X-Cerebras-3rd-Party-Integration=opencode,retains others;stage projection only. Cartesia no
located Core native LLM model/Settings adapter;declaration boundary,not categorical import/
runtime unavailability. Speech validation/lowering/lifecycle/auth/catalog downstream.

CC06: Independent source-config acceptance only;no mandatory runtime gap identified.
Fullr01/M0.32/auth lifecycle/catalog/model selection/wire/media/runtime stay open.
Technical closure provider modules,CartesiaSpeech/SpeechStream/media composition,common
schema/auth/route,Core CerebrasPlugin/mapping/generic chain. Preserve attempt histories.
