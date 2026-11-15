# TogetherAI / TypeSafeAI / VercelAIGateway — implementation brief v1.1

Analyst original_plan_contract. Independent tasks
`M0.32.r01.provider-{togetherai,typesafe-ai,vercel-ai-gateway}.config-coverage`,
attempt1/14 each; TV01–06 separately. Coordinator docs/data only: own prefix,
matching evidence, three counters/leaves/seven notices. Production/tests NONE.
Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **TV01:** TogetherAI LanguageModelOptions7 (not Config): apiKey/auth/baseURL/
  headers/generation/providerOptions/http. Settings apiKey/baseURL/headers/body plus
  OpenAI15/open keys; bind accepted nested options/Generation/HTTP. TypeSafeAI/Vercel
  Options5: apiKey/auth/baseURL/headers/http; no Settings/LLM/media facade. TypeSafe
  evaluation options open record. Vercel EvaluationOptions gateway optional with optional
  zeroDataRetention:boolean, only:string[], inner/outer open keys. configure defaults `{}`.
- **TV02:** Together provider/metadata togetherai, route togetherai-chat/protocol
  openai-chat, https://api.together.xyz/v1/chat/completions; unchanged ID/raw no-op auth.
  Configured compatibility only maxTokensField=max_tokens/supportsStore=false/
  supportsStrictMode=false. No GPT/provider-option defaults. Empty configured base model
  guard exact ProviderConfigurationError. TypeSafe evaluation provider typesafe-ai,
  captured metadata typesafe, system-one, https://api.typesafe.ai/v1/systemone.
  Vercel provider vercel-ai-gateway, vercel-evaluation, https://ai-gateway.vercel.sh/v1/evaluate.
  Unchanged IDs, deferred paths, remove exactly one final slash. Empty evaluation base
  survives construction; no invented runtime error envelope.
- **TV03:** Together direct rest before fixed endpoint/auth; reserved slots need cards.
  Settings peels apiKey/baseURL/body/headers, rest into providerOptions; body/headers
  shallow-copy. Contrast nested generation/http/providerOptions. Evaluation reads named
  Options only. Model HTTP → request HTTP; deployment headers → merged headers → auth.
  TypeSafe partial body merges request options then HTTP body, fixes model/state/questions,
  boolean questions lower to noul. Vercel HTTP body then fixed model/state/questions/
  providerOptions=req.options; no SystemOne lowering. Deferred source projections only.
- **TV04:** Explicit auth wins; lazy option failure fallbacks Together TOGETHER_API_KEY →
  TOGETHER_AI_API_KEY, TypeSafe TYPESAFE_API_KEY, Vercel AI_GATEWAY_API_KEY → VERCEL_OIDC_TOKEN;
  bearer. Empty/undefined permit fallback. Together strategy/defaults at configure;
  TypeSafe base/auth/HTTP at selection. Vercel HTTP at selection; deferred evaluate constructs
  URL, then encodes body, then constructs/applies auth. No actual loads.
- **TV05:** Global @ai-sdk/togetherai → native TogetherAI; applicable generic Core
  config/model/template/filter proof. No dedicated TogetherAI/TypeSafe native plugin.
  Vercel plugin requires AISDK-classified package normalized @ai-sdk/vercel, sets
  http-referer=https://opencode.ai/, x-title=opencode and SDK factory hook; not automatic
  native evaluation-module wiring. Generic import distinct from evaluation invocation;
  no import-unavailability claim. Schema/runtime/auth lifecycle/catalog downstream.
- **TV06:** Independent QA/review, every diff hunk/seven-file proofs, bounded outputs;
  first actual failure STOP affected attempt. Preserve11guards/193parents43/58/92,
  M030/65,matrix968/1/969,prior37profiles; target40/43 only after gates. K only,Nfalse,
  fullr01/M0.32 open. No source imports/config/effects/env/credentials/recordings/network/
  models/apps/tests. Explicit helper component/task/path bindings before apply.
