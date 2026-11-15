# Moonshot / OpenAI — public tester brief v1

Independently MO01–06 for `M0.32.r01.provider-moonshot.config-coverage` and
`M0.32.r01.provider-openai.config-coverage`, each attempt1/14. Plan first, await READY.
Public metadata read/hash only; exact allowlist and short authority spans. One bounded
output/call, navigation sizes are hints. Actual truncation/read failure/defect STOP.
No scripts/imports/API/config/environment/credentials/network/models/apps/tests/edits.

- **MO01:** Config apiKey/auth/baseURL/headers/generation/providerOptions/http, OpenAI
  additionally queryParams. Moonshot generic Settings default Chat: apiKey/baseURL/headers/
  body plus selected options/open keys. Generic witness4 versus effective Chat6 and
  Messages/Responses wrappers6. Chat reasoningEffort extensible string (low/high/max),
  thinking {type:string,keep?:string|null}; enabled/disabled and all known suggestions.
  Messages effort:string, metadata {user_id?:string|null}; Responses reasoningEffort/
  safetyIdentifier:string. OpenAI Settings organization/project/queryParams + OpenAI15
  options; exact nested accepted public schemas/credential alternatives/Generation/HTTP.
  Media options: image quality/background/moderation:string, outputCompression/partialImages:
  number; speech open record; transcription chunking_strategy:auto|{type:server_vad,
  prefix_padding_ms?,silence_duration_ms?,threshold?:number}, include:logprobs[], keywords/
  known_speaker_names/known_speaker_references:string[], temperature:number, open keys.
  imageGeneration helper action/background/inputFidelity/outputFormat/quality/size:string,
  outputCompression/partialImages:number; exact known suggestions and public declarations.
- **MO02:** Moonshot provider moonshotai/metadata moonshot/default Chat; Chat/Responses
  https://api.moonshot.ai/v1, Messages .../anthropic/v1; routes moonshot-chat/messages/
  responses and paths /chat/completions,/messages,/responses. OpenAI provider/metadata
  openai/default Responses, plus Chat and three media selectors; base https://api.openai.com/v1.
  IDs unchanged, raw LLM auth no-op. Empty LLM base: ProviderConfigurationError/tag
  ProviderConfiguration/provider corresponding ID, message
  `Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first`.
  Empty media base retained in descriptor.
- **MO03:** Moonshot Chat compatibility maxTokensField=max_tokens, supportsStore=false,
  supportsStrictMode=false, supportsPromptCacheKey=true, sanitizer=moonshot,
  reasoningField=reasoning_content. Messages requireSignature=false/sanitizer; Responses
  sanitizer only. No injected model-side thinking/effort defaults. OpenAI both selectors
  storefalse; ordinary Responses encrypted include. Eligible lowercase ID contains gpt-5
  except gpt-5-chat/gpt-5-pro→medium/auto/encrypted include. Responses low verbosity also
  requires gpt-5., excludes codex/-chat; Chat no automatic verbosity. Explicit options win.
  Settings nested generation/http/providerOptions remain options; body→HTTP body.
  Organization/project headers overridden by explicit matching headers. OpenAI direct extra
  endpoint can override prior endpoint at selector; Moonshot cannot. Media queryParams wins
  HTTP-query conflicts; LLM endpoint.query/http.query distinct channels.
- **MO04:** Image /images/generations or /images/edits; speech /audio/speech; transcription
  /audio/transcriptions. Config generation/providerOptions not media defaults. Require
  finite model-dependent request-boundary dispositions and native tool snake-case
  projections, not execution. Responses declares compaction endpoint+trigger and optional
  channel transport; no observed WebSocket/compaction claim.
- **MO05:** Lazy bearer fallback orders above, explicit auth wins. Exact Moonshot aliases
  and global OpenAI mapping; conditional Core only. OpenAI plugin existing transport??
  websocket; recognized hypothetical ChatGPT context selects
  https://chatgpt.com/backend-api/codex, originator opencode, x-codex-beta-features
  remote_compaction_v2, optional chatgpt-account-id. Lifecycle/catalog/session hooks downstream.
- **MO06:** Every diff hunk/seven-file proofs, independent verdicts. Preserve histories/
  11guards,28 prior profiles,parents43/58/92,M030/65,matrix968/1/969. Target30/43 only after gates;
  full r01/M0.32/runtime open. Raw source/catalog/typeindex/full plans hash-only. No production
  search/implementation briefs/helpers/validators/introspection. Exact manifest once, actual exit.
