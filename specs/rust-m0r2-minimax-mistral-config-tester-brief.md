# MiniMax / Mistral — public tester brief v1

Independently validate MM01–06 for `M0.32.r01.provider-minimax.config-coverage`
and `M0.32.r01.provider-mistral.config-coverage`, each attempt1/14. Plan first,
await READY. Public metadata read/hash only; exact operation allowlist and authority
spans. One bounded output per read; navigation sizes are hints, not acceptance.
Actual truncation/read failure or defect requires STOP. No scripts/imports/API/
environment/credentials/network/models/apps/tests/edits.

- **MM01:** MiniMax Config fields apiKey/auth/baseURL/headers/generation/
  providerOptions/http; generic Settings<Options=Messages>: key/baseURL/headers/body
  plus selected options/open keys. Exact option domains: Messages thinking optional
  {type:adaptive|disabled}, metadata optional {user_id?:string|null}; Chat thinking
  optional {type:string} (known adaptive/disabled, open), reasoningSplit boolean;
  Responses reasoningEffort extensible string (known none/minimal/low/medium/high).
  ProviderOptionsInput is their union. Distinguish the four-member generic Settings
  index witness from effective default Messages6, Chat6, Responses5; an empty union
  member list does not mean no options. Mistral LanguageModelOptions, not Config,
  same7 connection/default fields. Own Settings options: safePrompt:boolean,
  documentImageLimit/documentPageLimit:number, parallelToolCalls:boolean,
  reasoningEffort:string (known none/minimal/low/medium/high/xhigh), promptMode literal
  reasoning, promptCacheKey:string. All optional plus open keys. Require exact public
  credential/Generation/HTTP pointers; no wholesale OpenAI15/Anthropic13 substitution.
- **MM02:** MiniMax provider/metadata minimax, model=Messages. Route/protocol and base/path:
  minimax-messages/anthropic-messages, https://api.minimax.io/anthropic/v1/messages;
  minimax-chat/minimax-chat, https://api.minimax.io/v1/chat/completions;
  minimax-responses/open-responses, https://api.minimax.io/v1/responses. Messages declares
  anthropic-version2023-06-01. Mistral provider/metadata mistral, route/protocol
  mistral-chat, https://api.mistral.ai/v1/chat/completions. IDs unchanged, raw routes
  default bases/no-op auth. Supplied base replaces complete selected base. Empty base
  gives ProviderConfigurationError/tag ProviderConfiguration/provider minimax or mistral,
  message `Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first`.
- **MM03:** MiniMax Chat compatibility specifies only supportsStore=false/
  supportsStrictMode=false. Deferred reasoning_split defaults true; explicit false wins.
  No factory thinking default, Responses store/include, GPT5 or built-in compaction.
  Documented M3/M2 model-side thinking behavior is not observed execution. Mistral
  adds no facade compatibility override or OpenAI default options.
- **MM04:** Direct generation.temperature0 is a default. Settings
  `{generation:{temperature:0},http:{body:{old:1}},providerOptions:{marker:1},body:{new:1}}`
  gives HTTP body new1 and the three nested entries inside providerOptions, no
  temperature0 generation or old HTTP default. Direct reserved descriptors may change;
  endpoint/auth stay configured. Settings extras only options. Both configure inputs
  default {}. MiniMax applies defaults at selector, Mistral at configure. Explicit auth
  wins; lazy option→MINIMAX_API_KEY/MISTRAL_API_KEY failure fallback, bearer;
  empty/undefined may fall back, no credential loading observed.
- **MM05:** Four MiniMax contexts map to distinct slash wrappers; global Mistral alias.
  Rewrite removes headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/
  compatibility; existing target overlays win. Generic Core proof stays conditional;
  no automatic CN endpoint or runtime usability claim.
- **MM06:** Every planning diff hunk and seven file insertion proofs; notices/two leaves
  only. Independent verdicts; preserve history/guards/counts43/58/92,30/65,968/1/969 and
  prior26 profiles. Target28/43 only after gates. Full r01/M0.32/runtime remain open.

Raw source/full catalog/type index/full original and proposed plans hash-only.
No production search, implementation briefs/helpers/programs/validators/introspection.
Exact manifest command once after required reads; report actual exit and applicability.
