# Groq / Meta — public tester brief v1.2

Independently validate GM01–06 for `M0.32.r01.provider-groq.config-coverage` and
`M0.32.r01.provider-meta.config-coverage`, each attempt4/14. Public documentary QA,
plan first, await READY. Read/hash only within exact public operation allowlist.

- **GM01:** LanguageModelOptions, not Config, declares apiKey/auth/baseURL/headers/
  generation/providerOptions/http. Typed key/auth alternatives; Settings apiKey string,
  baseURL/headers/body and open options. Groq named options: reasoningEffort:string,
  includeReasoning/parallelToolCalls:boolean, serviceTier/user:string. Meta Config/Settings
  options: store/metadata/safetyIdentifier/streamOptions/topLogprobs/reasoningEffort/
  reasoningSummary/include/textVerbosity/serviceTier/truncation/allowedTools/maxToolCalls/
  parallelToolCalls/thinking/effort. Result options Responses/Chat: first14;
  Messages7: thinking/effort/outputConfig/output_config/serviceTier/service_tier/metadata.
  Exact public nested shapes, including thinking two budget forms without XOR,
  metadata/output aliases and common Generation/HTTP. No declared contextManagement.
- **GM02:** Groq provider groq/metadata openai, route/protocol groq-chat;
  https://api.groq.com/openai/v1, /chat/completions. Compatibility exactly
  maxTokensField=max_completion_tokens, reasoningField=reasoning, requireReasoning=false,
  supportsStore=false, supportsStrictMode=false. Meta provider/metadata meta, model
  defaults Responses; base https://api.meta.ai/v1; routes/protocols
  meta-responses/meta-responses at /responses, meta-chat/openai-chat at /chat/completions,
  meta-messages/meta-messages at /messages. IDs unchanged. Raw routes default bases and
  no-op auth. Empty configured LLM base: ProviderConfigurationError/tag
  ProviderConfiguration/provider groq or meta, message
  `Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first`.
- **GM03:** Direct generation.temperature0 is a default. Settings
  `{generation:{temperature:0},http:{body:{old:1}},providerOptions:{marker:1},body:{new:1}}`
  gives HTTP body new1 plus the three nested entries inside providerOptions, no
  temperature0 generation or old HTTP default. Direct reserved descriptor controls may
  change; endpoint/auth stay configured. Settings extras remain options. Groq no GPT5
  defaults; deferred case-sensitive openai/gpt-oss- prefix uses includeReasoning,
  other IDs reasoning_format parsed. Meta Responses store:false/encrypted include,
  HTTP/SSE only. Chat compatibility max_completion_tokens/supportsStore=false/
  supportsPromptCacheKey=true. Messages adaptive/display omitted/requireSignature=false.
  No built-in compaction/GPT5 defaults/inherited Anthropic version header.
- **GM04:** Meta image inline meta-images; empty images→/images/generations,
  nonempty→/images/edits. Config generation/providerOptions not inherited as image
  defaults; empty base survives descriptor. ImageOptions responseFormat/reasoningStrength
  strings; toolEnablement optional enable_image_search/enable_web_search/enable_shell
  booleans. webSearch options searchContextSize:string and userLocation optional
  city/region/country/timezone strings; native projection search_context_size,
  user_location with type approximate. imageGeneration options size/outputFormat/
  reasoningStrength strings, enableImageSearch/enableWebSearch/enableShell booleans;
  native.meta projection has type image_generation and snake-case keys. Both native
  tools declare empty object input schema/additionalProperties:false. Defined-value
  projections only, no tool execution/serialization claim.
- **GM05:** Explicit auth wins, otherwise lazy option→GROQ_API_KEY/META_API_KEY failure
  fallback and bearer. Empty/undefined permits fallback; no credential loading.
  Global Groq alias versus context Meta slash wrappers; generic Core boundaries
  conditional. Distinguish loading, rewrite and credential projection claims.
- **GM06:** Inspect every planning diff hunk and seven file insertion proofs;
  notices/two leaves only. Preserve history, independent budgets,24 prior profiles,
  parents43/58/92,M030/65,matrix968/1/969. Target26/43 only after independent gates.
  K source contracts only; runtime/full r01/M0.32 unobserved/open.

No source search, implementation brief/helpers/validators/programs/imports/API/config,
actual env/credentials/network/models/apps/tests/edits. Raw source/full catalog/type
index/full original/proposed plans hash-only. Exact manifest command once, actual exit.
First failed check/read stops affected leaf; shared setup failure stops both.

Operation clarification v1.2: use the precise bounded public reads in operation4.
Never concatenate complete authority files; stop on truncated output. Same GM01–06.

Analyst root recheck v1.2: GM01–06 unchanged. One file/range/output per call,
output budget10000; suggested250line chunks are navigation, not acceptance.
Actual truncation/read error stops QA. Read all required records/diffs/proofs;
accepted authorities only the exact short allowed spans. Prior1/2/3 artifacts retained.
