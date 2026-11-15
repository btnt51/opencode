# Groq / Meta — implementation brief v1.2

Analyst original_plan_contract. Independent tasks
`M0.32.r01.provider-groq.config-coverage` and
`M0.32.r01.provider-meta.config-coverage`, each attempt4/14; GM01–06 separately.
Coordinator owns `specs/rust-m0r2-groq-meta-config-*`, matching evidence,
two own counter entries/leaves/seven notices. Production/tests NONE.
Pin `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **GM01:** Both declare LanguageModelOptions, not Config: apiKey/auth/baseURL/
  headers/generation/providerOptions/http; typed key/auth alternatives. Settings key
  string, baseURL/headers/body plus open provider options. Groq options only
  reasoningEffort/includeReasoning/parallelToolCalls/serviceTier/user, not OpenAI15.
  Meta Config/Settings options OpenResponses14 + thinking/effort; result types
  Responses/Chat14, Messages subset7 thinking/effort/outputConfig/output_config/
  serviceTier/service_tier/metadata. Exact nested pointers; no thinking XOR inference.
- **GM02:** Groq provider groq, metadata openai, route/protocol groq-chat,
  https://api.groq.com/openai/v1, /chat/completions. Compatibility exactly
  maxTokensField=max_completion_tokens, reasoningField=reasoning, requireReasoning=false,
  supportsStore=false, supportsStrictMode=false. Meta provider/metadata meta, default
  model=Responses. Routes meta-responses/meta-chat/meta-messages with protocols
  meta-responses/openai-chat/meta-messages; base https://api.meta.ai/v1 and paths
  /responses,/chat/completions,/messages. IDs unchanged. Raw default bases/Auth.none;
  configured empty LLM base endpoint guard, media empty base survives descriptor.
- **GM03:** Direct rest before fixed endpoint/auth, including compatible reserved controls.
  Settings removes apiKey/baseURL/body/headers; rest only providerOptions, including
  nested generation/http/providerOptions/auth. Meta does not copy headers at adapter
  step; Groq does. Groq no GPT5 defaults; deferred case-sensitive openai/gpt-oss-
  prefix uses includeReasoning, others reasoning_format parsed. Meta Responses defaults
  store:false/include encrypted, HTTP/SSE only. Chat compatibility max_completion_tokens/
  supportsStore=false/supportsPromptCacheKey=true. Messages adaptive/display omitted,
  requireSignature=false; no inherited Anthropic version header, GPT5 helper or compaction.
- **GM04:** Meta image inline meta-images; only base/auth/headers/http forwarded,
  HTTP normalized at selection; nonempty images selects edits otherwise generations.
  ImageOptions responseFormat/reasoningStrength strings, toolEnablement three optional
  snake-case booleans. webSearch/imageGeneration helpers are native tool specifications,
  not Config defaults/executed tools. Exact option shapes and defined projections;
  distinguish undefined properties from serialization/omission. Wire/validation downstream.
- **GM05:** Explicit auth wins, otherwise lazy option failure fallback to GROQ_API_KEY
  or META_API_KEY, bearer. Empty/undefined option permits fallback; no loading executed.
  Global @ai-sdk/groq→native Groq. Context meta maps openai-compatible/anthropic/openai
  to /meta/chat,/messages,/responses. No dedicated built-in Groq/Meta plugin located.
  Generic ingestion/model/template/filter only under matching hypotheses; absence of
  flat built-in loader does not imply import unavailability.
- **GM06:** Independent public QA and semantic source review, every diff hunk and seven
  insertion proofs. Source K only, not runtime/full r01/M0.32. No mandatory runtime gap
  for this bounded scope. Preserve24 profiles,11 guards,193parents43/58/92,M030/65,
  matrix968/1/969. First failed check/setup/review ends affected attempt; shared setup
  affects both. No imports/config/effects/actual env/credentials/network/models/apps/tests.

Operation clarification v1.2: use the precise bounded public reads in operation4.
Never concatenate complete authority files; stop on truncated output. Same GM01–06.

Analyst root recheck v1.2: GM01–06 unchanged. One file/range/output per call,
output budget10000; suggested250line chunks are navigation, not acceptance.
Actual truncation/read error stops QA. Read all required records/diffs/proofs;
accepted authorities only the exact short allowed spans. Prior1/2/3 artifacts retained.
