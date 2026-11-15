# MiniMax / Mistral — implementation brief v1

Analyst original_plan_contract. Independent tasks
`M0.32.r01.provider-minimax.config-coverage` and
`M0.32.r01.provider-mistral.config-coverage`, each attempt1/14; MM01–06 separately.
Coordinator owns `specs/rust-m0r2-minimax-mistral-config-*`, matching evidence,
two own counters/leaves/seven notices. Production/tests NONE.
Pin `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **MM01:** MiniMax declares Config: apiKey/auth/baseURL/headers/generation/
  providerOptions/http; ProviderOptionsInput union of three small option domains.
  Generic Settings<Options=MessagesOptionsInput>: key/baseURL/headers/body plus
  selected options/open keys. The uninstantiated public-index Settings witness has
  four members; separately establish effective default Messages6, Chat6, Responses5.
  Messages thinking type adaptive|disabled and metadata.user_id string|null; Chat
  thinking type extensible string, reasoningSplit boolean; Responses reasoningEffort
  extensible string (none/minimal/low/medium/high). Union witness has no own members,
  not an empty effective option domain. Mistral LanguageModelOptions, not Config,
  uses same7 connection/default fields. Own7 options/open keys: safePrompt boolean,
  documentImageLimit/documentPageLimit numbers, parallelToolCalls boolean,
  reasoningEffort extensible string, promptMode literal reasoning, promptCacheKey string.
  Exact credential/Generation/HTTP public pointers; no wholesale OpenAI/Anthropic reuse.
- **MM02:** MiniMax provider/metadata minimax; model=Messages. Routes/protocols:
  minimax-messages/anthropic-messages at https://api.minimax.io/anthropic/v1/messages;
  minimax-chat/minimax-chat and minimax-responses/open-responses at
  https://api.minimax.io/v1/chat/completions and /responses. Messages version header
  2023-06-01. Mistral provider/metadata mistral, mistral-chat route/protocol,
  https://api.mistral.ai/v1/chat/completions. IDs unchanged. Raw routes defaults/Auth.none;
  configured bearer; empty configured base errors at model endpoint guard.
- **MM03:** MiniMax Chat compatibility only supportsStore:false/supportsStrictMode:false;
  other selectors none. Responses no store/include/GPT5/compaction injection; Messages
  no factory thinking default. M3/M2 rules are provider documentation, not observations.
  Deferred Chat reasoning_split defaults true, explicit false wins. Mistral adds no
  facade compatibility/default-option helper; own protocol, not OpenAI wire semantics.
- **MM04:** Direct rest before fixed endpoint/auth; compatible extra id/provider/metadata/
  transport/compact may affect descriptor. MiniMax applies route.with at selector,
  Mistral at configure. Settings peels apiKey/baseURL/body/headers; rest only options,
  including nested generation/http/providerOptions/auth. MiniMax headers passed;
  Mistral copied; body copied into HTTP body. Configure inputs default {}. Explicit
  auth wins; lazy option failure fallback MINIMAX_API_KEY/MISTRAL_API_KEY, bearer;
  empty/undefined may fall back. No credential loads.
- **MM05:** MiniMax four contexts minimax/minimax-cn/minimax-coding-plan/
  minimax-cn-coding-plan map openai-compatible/anthropic/openai to /minimax/chat/
  messages/responses. Wrappers retain option types; no automatic CN endpoint inferred.
  Global @ai-sdk/mistral→native Mistral. No dedicated built-in plugins located.
  Generic ingestion/filter/template proof conditional; catalog/auth/wire/runtime open.
- **MM06:** Independent public QA/source review, every diff hunk/seven-file proofs.
  Source K only, full r01/M0.32 open. Preserve26 profiles,11 guards,193parents43/58/92,
  M030/65,matrix968/1/969. No mandatory runtime gap for bounded K scope. One bounded
  output per read; navigation sizes are hints. Actual failed check/read/truncation ends
  affected attempt; shared setup both. No source execution/imports/config/effects/
  actualenv/credentials/.aws/recordings/network/models/apps/tests.
