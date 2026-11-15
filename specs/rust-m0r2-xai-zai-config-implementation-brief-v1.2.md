# XAI / ZAI / ZAICodingPlan — implementation brief v1.2

Analyst original_plan_contract. Independent tasks
`M0.32.r01.provider-{xai,zai,zai-coding-plan}.config-coverage`, attempt3/14 each;
XZ01–06 separately. Coordinator docs only ownprefix/matching evidence/three counters/
leaves/seven notices; production/tests NONE. Pin `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **XZ01:** XAI LanguageModelOptions, ZAI/Coding Config: apiKey/auth/baseURL/headers/
  generation/providerOptions/http. Settings apiKey/baseURL/headers/body plus own options,
  open keys; Coding generic Settings defaults Chat. XAIProviderOptionsInput is
  OpenAIOptionsInput & contextManagement?:never, not interchangeable OpenResponses alias.
  ZAI Chat7, Coding union Chat/Messages/Responses; bind exact nested/media declarations.
- **XZ02:** XAI default Responses, also Chat/image/video, provider/metadata xai/base
  https://api.x.ai/v1. Responses route openai-responses/protocol xai-responses/path
  /responses; Chat openai-compatible-chat/openai-chat,/chat/completions. Image inline,
  video queued. ZAI provider/metadata zai, default Chat plus image, base
  https://api.z.ai/api/paas/v4. Coding provider zai-coding-plan/metadata zai, default Chat,
  also Messages/Responses, no media. Bases /api/coding/paas/v4,/api/anthropic/v1,/api/v1.
  IDs unchanged, no prefix dispatch. Stale callable-configure/image-only README wording
  resolved by declared object selectors, no execution needed.
- **XZ03:** XAI Responses store:false/encrypted include, endpoint-only compaction,
  24-minute optional channel rotation. Store:false disables continuation, otherwise strip
  instructions. Chat deferred truthy promptCacheKey→x-grok-conv-id. No GPT helper.
  ZAI/Coding Chat compatibility maxTokensField=max_tokens/supportsStore=false/
  supportsStrictMode=false/reasoningField=reasoning_content/zaiToolStream=false.
  Coding Messages requireSignature:false/version2023-06-01; Responses no auto store/
  include/compaction. Documented model reasoning behavior is not factory injection.
- **XZ04:** Direct rest before fixed endpoint/auth, other reserved slots need cards.
  Settings peels apiKey/baseURL/body/headers; rest only providerOptions. Media only base/
  auth/headers/http, not Config generation/providerOptions. Headers passed/body copied.
  XAI LLM routes/auth at configure, media at selection. ZAI route/auth at selector;
  Coding auth at configure/routes at selection. Explicit auth wins; lazy option failure
  → XAI_API_KEY or ZAI_API_KEY, bearer; empty/undefined may fall back. Empty LLM base hits
  selected Route.model guard; empty media base survives construction.
- **XZ05:** Exact XAI image/edit/video-generation/edit/extend and ZAI image path/options/
  follow-up schemas. Validation, contextManagement runtime rejection, signing/auth loading,
  wire/compaction/media lifecycle downstream. Global @ai-sdk/xai→native XAI. Contexts
  zai/zhipuai→zai/chat; coding contexts map three API aliases to Coding wrappers.
  XAI plugin config stage transport existing??websocket; OAuth migration/discovery/
  lifecycle excluded. No dedicated ZAI plugin. Filtering/loading/rewrite predicates separate.
- **XZ06:** Before apply verify current helper component/task IDs/Q/proposals. Independent
  QA/review, EVERY diff hunk/seven-file proofs, bounded reads/actual failure STOP.
  Preserve11guards/193parents43/58/92,M030/65,matrix968/1/969,prior40profiles.
  Target43/43 K source-config only; fullr01/M0.32/M0 not closed. No imports/config/effects/
  env/credentials/recordings/network/models/apps/tests.

## Analyst root recheck/accounting v1.2

XZ01–06 unchanged. Preparations1/2 unsuccessful before source/public QA/plan mutation;
helpers/briefs/failure receipts and histories immutable. Source/current/finalization/
acceptance3. No source packages1/2 or PASS1/2 claimed. Read only actual operation3
allowlist. Immutable accepted Mantle reference1.json span142–232 remains; version
only own artifacts. No new runtime/semantic checks.
Current Q m0r2-xai-zai-config-r3, helper3/counter-before3; syntax/authorityidentity/
taskIDs/currentQ and every own operation/allowlist/manifest name verified before publication.
