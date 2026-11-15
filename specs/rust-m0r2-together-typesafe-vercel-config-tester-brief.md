# TogetherAI / TypeSafeAI / VercelAIGateway — public tester brief v1.1

Independent `M0.32.r01.provider-{togetherai,typesafe-ai,vercel-ai-gateway}.config-coverage`,
attempt1/14 each. TV01–06 separately. Plan first, await READY. Bounded one-output public
read/hash calls, navigation hints only; actual truncation/read failure/defect STOP.
No scripts/imports/API/environment/credentials/network execution; exact operation allowlist.

- **TV01:** TogetherAI LanguageModelOptions7, not Config: apiKey/auth/baseURL/headers/
  generation/providerOptions/http. Settings apiKey/baseURL/headers/body plus OpenAI15:
  store/metadata/safetyIdentifier/streamOptions/topLogprobs/reasoningEffort/reasoningSummary/
  include/textVerbosity/serviceTier/truncation/allowedTools/maxToolCalls/parallelToolCalls/
  contextManagement. Accepted Mantle OpenAIOptions/option_shapes and Alibaba Generation/
  HTTP shapes apply only to types. Config credentials allow string/redacted/config or
  explicit auth alternatives; Settings apiKey string. TypeSafe/Vercel Options5: apiKey/
  auth/baseURL/headers/http; no Settings/LLM/media facade. TypeSafe evaluation open record;
  Vercel gateway optional {zeroDataRetention?:boolean,only?:string[],open keys}, outer open keys.
- **TV02:** Together configure defaults `{}`, unchanged ID/provider+metadata togetherai,
  route togetherai-chat/protocol openai-chat, https://api.together.xyz/v1/chat/completions;
  raw auth no-op. Compatibility exactly maxTokensField=max_tokens/supportsStore=false/
  supportsStrictMode=false; no GPT defaults/extra flags. Empty configured base error:
  ProviderConfigurationError, tag ProviderConfiguration, provider togetherai, message
  `Route.model(togetherai-chat) requires an endpoint baseURL — configure it on the route first`.
  TypeSafe evaluation provider typesafe-ai/captured metadata typesafe/system-one/base
  https://api.typesafe.ai/v1; Vercel vercel-ai-gateway/vercel-evaluation/base
  https://ai-gateway.vercel.sh/v1. IDs unchanged. Deferred suffix /systemone vs /evaluate;
  exactly one trailing slash removed. Empty base survives evaluation model construction;
  no request success/error-envelope claim.
- **TV03:** Together direct generation.temperature0 is a default; Settings nested
  generation/http/providerOptions become providerOptions entries, body becomes HTTP body.
  Direct reserved descriptors may change, endpoint/auth fixed. Settings headers/body copied.
  Evaluation Options extras ignored as controls. Model HTTP → request HTTP; deployment
  headers → merged HTTP headers → auth. Partial body cards: TypeSafe options marker=option,
  HTTP marker=http/model=attempt → marker http, actual model/state/questions fixed,
  boolean question → noul. Vercel HTTP model=attempt/providerOptions={bad:true}/marker=http,
  request options gateway.only=[fixture] → actual model, marker http, providerOptions exactly
  request options; no SystemOne lowering. These are deferred projections, not execution.
- **TV04:** Explicit auth wins; lazy option failure fallbacks Together TOGETHER_API_KEY →
  TOGETHER_AI_API_KEY; TypeSafe TYPESAFE_API_KEY; Vercel AI_GATEWAY_API_KEY → VERCEL_OIDC_TOKEN.
  Bearer; empty/undefined may fall back. Together strategy at configure; TypeSafe at
  selection. Vercel HTTP at selection, deferred URL before body encoding and auth after
  encoding. No credential load observed.
- **TV05/06:** Together global alias and conditional Core proof. Vercel plugin’s AISDK
  @ai-sdk/vercel condition/header projection does not establish native evaluation wiring.
  Generic loading proves neither evaluation invocation nor unavailability. All schemas/
  wire/auth/catalog/lifecycle runtime unqualified. Every diff hunk/seven-file proofs;
  preserve history/11guards/193parents43/58/92,M030/65,matrix968/1/969,prior37profiles.
  Gated target40/43; K only,N unobserved; fullr01/M0.32 open.
