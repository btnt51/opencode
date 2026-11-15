# Moonshot / OpenAI — implementation brief v1

Analyst original_plan_contract. Tasks `M0.32.r01.provider-moonshot.config-coverage`
and `M0.32.r01.provider-openai.config-coverage`, independent attempt1/14, MO01–06.
Coordinator docs only: `specs/rust-m0r2-moonshot-openai-config-*`, matching evidence,
two own counters/leaves/seven notices. Production/tests NONE. Pin
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **MO01:** Config fields apiKey/auth/baseURL/headers/generation/providerOptions/http;
  OpenAI adds queryParams. Moonshot Settings<Options=ChatOptionsInput> key/baseURL/
  headers/body plus selected options/open keys. Generic witness4 differs from effective
  default Chat6; Messages/Responses wrappers6. Chat reasoningEffort extensible low/high/max;
  thinking type extensible enabled/disabled, optional keep extensible all|null. Messages
  effort and metadata.user_id optional string|null; Responses reasoningEffort/safetyIdentifier.
  OpenAI Settings adds organization/project/queryParams and OpenAI15 options. Exact
  nested types/typed credentials/Generation/HTTP pointers, no wholesale provider reuse.
- **MO02:** Moonshot ID moonshotai/metadata moonshot/default Chat. Routes moonshot-chat/
  messages/responses; protocols moonshot-chat/anthropic-messages/open-responses; Chat/
  Responses base https://api.moonshot.ai/v1, Messages .../anthropic/v1. Standard paths
  /chat/completions,/messages,/responses. OpenAI default Responses plus Chat/image/speech/
  transcription. LLM routes/protocols openai-responses/openai-chat, base
  https://api.openai.com/v1. Raw no-op auth; Responses raw encrypted include/compaction.
  IDs unchanged. Empty LLM base model guard; empty media base survives descriptor.
- **MO03:** Moonshot rest before fixed endpoint/auth. Chat compatibility max_tokens,
  storefalse/strictfalse/promptCachetrue/sanitizer moonshot/reasoning_content; Messages
  requireSignaturefalse/sanitizer, Responses sanitizer only. No effort/thinking/store
  defaults. OpenAI endpoint/auth configured first, then selector defaults-rest, including
  compatible extra endpoint/id/provider/metadata/transport/compact. Settings rest only
  providerOptions; organization/project headers lose to explicit matching given headers.
  LLM endpoint.query versus http.query remain separate; media queryParams overrides
  input.http.query. Media only auth/base/headers/http/query, not generation/providerOptions.
  Exact helper lowercase contains gpt-5 except gpt-5-chat/gpt-5-pro: medium/auto/encrypted
  include; Responses additionally low verbosity for gpt-5. without codex/-chat. Both
  selectors storefalse, raw Responses include persists, explicit defined options overlay;
  no model ID normalization.
- **MO04:** Exact image5/speech open record/transcription6 option shapes and imageGeneration
  helper8. Image generate/edit, speech/transcription paths; finite model-dependent request
  validation dispositions remain downstream, not omitted selectors. Tool spec declarative.
  Responses compaction endpoint+trigger; optional supplied WebSocket/channel,55-minute
  rotation/default openai-beta header. No transport/compaction/media runtime qualification.
- **MO05:** Lazy bearer option→MOONSHOT_API_KEY→MOONSHOTAI_API_KEY or OPENAI_API_KEY;
  explicit auth wins. Moonshot contexts kimi-for-coding/moonshotai/moonshotai-cn to three
  wrappers; global @ai-sdk/openai→native root. Generic Core proof only matching rewrite;
  built-in loader versus rewrite/native classification separate. Actual OpenAI plugin
  provider stage transport existing??websocket; conditional recognized ChatGPT context
  selects Codex base/headers. OAuth acquisition/refresh, catalog/model filtering and session
  request hooks remain downstream, not executed/accepted.
- **MO06:** Independent public QA/source review, every diff hunk/seven-file proofs.
  Preserve28profiles/11guards/193parents43/58/92,M030/65,matrix968/1/969; target30 only after
  gates, full r01/M0.32 open. No mandatory runtime gap for bounded K scope. One bounded
  output/read, navigation hints only; first actual failure/truncation ends affected attempt,
  shared setup both. No eval/imports/config/effects/actualenv/credentials/network/models/apps/tests.
