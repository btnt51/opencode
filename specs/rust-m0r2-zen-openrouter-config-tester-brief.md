# OpenCodeZen / OpenRouter — public tester brief v1

Independently ZR01–06 for `M0.32.r01.provider-opencode-zen.config-coverage` and
`M0.32.r01.provider-openrouter.config-coverage`, each attempt1/14. Plan first, await READY.
Public metadata read/hash only, exact allowlist/authority spans, one bounded output/call.
Navigation sizes hints; actual truncation/read error/defect STOP. No scripts/imports/
API/config/env/credentials/network/models/apps/tests/edits.

- **ZR01:** Zen Options apiKey/auth/baseURL/headers/http; no Config/Settings/LLM model/
  routes/media facade. experimental.evaluation preserves model ID, provider opencode,
  SystemOne configuration response metadata key opencode, route system-one. OpenRouter
  LanguageModelOptions apiKey/auth/baseURL/headers/generation/providerOptions/http; Settings
  key/base/headers/body plus open request options. Model always Chat; evaluation separate.
  Exact credential/HTTP/Generation pointers, no invented OpenAI option domain.
- **ZR02:** Optional own options: debug:{echo_upstream_body?:boolean}, models:string[],
  plugins:Plugin[], provider:Routing, reasoning:{enabled?,exclude?:boolean,effort?:string,
  max_tokens?:number}, usage:boolean|{include:boolean}, user:string, web_search_options:
  {max_results?:number,search_prompt?,engine?:string}; open keys. Routing: order/only/ignore/
  quantizations:string[], allow_fallbacks/require_parameters/zdr:boolean, data_collection/
  sort:string, max_price:{prompt?,completion?,image?,audio?,request?:number|string}; open keys.
  Plugin variants: web(max_results/search_prompt/engine), file-parser(max_files/pdf.engine),
  moderation, response-healing, auto-router(allowed_models), arbitrary string id/open keys.
  Evaluation: provider:Routing, session_id:string, trace:unknown record, user:string/open
  keys; Zen evaluation open record. Known strings are suggestions; future plugin branch
  remains allowed, no strict closed validation or runtime wire support inferred.
- **ZR03:** Zen base https://opencode.ai/zen/v1; OpenRouter https://openrouter.ai/api/v1.
  Evaluation URL projection removes one trailing slash then /systemone; empty base
  survives model construction. OpenRouter raw Chat route openrouter/protocol
  openrouter-chat/metadata openrouter, /chat/completions, default base/no-op auth;
  configured compatibility only supportsPromptCacheKey:true. No GPT5/store defaults or
  compaction. Empty LLM base: ProviderConfigurationError/tag ProviderConfiguration/
  provider openrouter/message `Route.model(openrouter) requires an endpoint baseURL — configure it on the route first`.
- **ZR04:** Zen extra config defaults/controls ignored. OpenRouter direct reserved id/
  provider/metadata/transport/compact may affect LLM descriptor, endpoint/auth stay selected;
  Settings nested generation/http/providerOptions only options, body→HTTP body. Evaluation
  ignores generation/providerOptions. Explicit auth or lazy failure fallback to respective
  API key variable, empty/undefined may fall back; no credential loading. Model HTTP→
  request HTTP, deployment headers before merged HTTP headers, auth later. Deferred
  bodyOptions usage omitted/true→include:true, false→include:false, record preserved;
  arrays/records/string type guards, promptCacheKey removed, unknown rest retained. This
  projection is not full wire-body execution; cache/reasoning history remain downstream.
- **ZR05:** Global OpenRouter alias; legacy header projections and overlays, distinct
  plugin HTTP-Referer=https://opencode.ai/ and X-Title=opencode stage. Zen registry no-key
  public setting conditional, no automatic evaluation wiring/facade fallback. Remote config
  retrieval, catalog, OAuth, session/policy/websearch lifecycle unqualified.
- **ZR06:** Independent verdicts/every diff hunk/seven-file proofs, preserve history/
  11guards/32profiles,parents43/58/92,M030/65,matrix968/1/969; target34/43 after gates,
  full r01/M0.32/runtime open. Raw source/catalog/typeindex/full plans hash-only.

No production search/implementation briefs/helpers/programs/validators/introspection;
exact provided manifest once after required reads, actual exit/applicability.
