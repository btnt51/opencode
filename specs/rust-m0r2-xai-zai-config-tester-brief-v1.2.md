# XAI / ZAI / ZAICodingPlan — public tester brief v1.2

Independent `M0.32.r01.provider-{xai,zai,zai-coding-plan}.config-coverage`, attempt3/14
each; XZ01–06 separately. Plan first, await READY. Exact operation allowlist/spans,
bounded one-output read/hash calls; actual truncation/readerror/defect STOP. No scripts/
imports/API/environment/credentials/network execution. Raw source/fullplans/typeindex
catalogs hash-only. No edits/tests/runtime checks.

- **XZ01:** XAI LanguageModelOptions (not Config), both ZAI Configs: apiKey/auth/baseURL/
  headers/generation/providerOptions/http. Settings base4 apiKey/baseURL/headers/body plus
  own options/open keys; Coding generic defaults Chat. Exact credential/HTTP/Generation
  types required. XAI inherits store/metadata/safetyIdentifier/streamOptions/topLogprobs/
  reasoningEffort/reasoningSummary/include/textVerbosity/serviceTier/truncation/allowedTools/
  maxToolCalls/parallelToolCalls; contextManagement?:never, not a supplied compaction config.
  ZAI Chat7: reasoningEffort:string, thinking:{type?:string,clear_thinking?:boolean},
  toolStream/doSample:boolean, responseFormat:{type:string}, requestID/userID:string.
  Coding Messages effort:string, thinking:{type:string}, no mandatory Anthropic budget;
  Responses reasoningEffort:string. Named fields optional; suggestions keep open strings.
  Media open-key types: XAI image resolution/responseFormat/response_format:string;
  video mode:edit|extend, reference_audios:{voice_id:string}[]; ZAI image quality/userID:string.
- **XZ02:** Configure returns selector objects. XAI default Responses, also Chat/image/
  video, provider/metadata xai/base https://api.x.ai/v1. Routes openai-responses/xai-responses
  and openai-compatible-chat/openai-chat, /responses and /chat/completions. ZAI default
  Chat plus image, provider/metadata zai/base https://api.z.ai/api/paas/v4. Coding provider
  zai-coding-plan/metadata zai, routes zai-coding-chat/messages/responses, bases
  https://api.z.ai/api/coding/paas/v4, https://api.z.ai/api/anthropic/v1,
  https://api.z.ai/api/v1. IDs unchanged. Raw default bases/no-op auth. Empty LLM base:
  ProviderConfigurationError/tag ProviderConfiguration/provider selected namespace,
  `Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first`.
  Empty media base survives construction.
- **XZ03:** XAI Responses defaults store:false/include:[reasoning.encrypted_content],
  endpoint compaction only/24-minute optional channel rotation. Continuation store:false
  disabled, otherwise instructions removed. Chat truthy promptCacheKey declares x-grok-conv-id.
  ZAI/Coding Chat compatibility exactly max_tokens/storefalse/strictfalse/reasoning_content/
  zaiToolStreamfalse. Coding Messages requireSignaturefalse/version2023-06-01; Responses
  no injected store/include/compaction. No GPT defaults.
- **XZ04:** Direct generation is default; Settings generation/http/providerOptions remain
  options, body becomes HTTP body. Other direct reserved slots may change, endpoint/auth
  selected. Media ignores Config generation/providerOptions. Explicit auth wins; lazy
  option→XAI_API_KEY/ZAI_API_KEY failure fallback, bearer, no actual loads.
- **XZ05:** XAI image inline /images/generations or /images/edits. Video queued no video
  → /videos/generations; video+extend → /videos/extensions; otherwise /videos/edits;
  token requestID follows /videos/<requestID>. ZAI image inline /images/generations.
  Exact contextual aliases/XAI existing??websocket config stage; OAuth/catalog/runtime
  unqualified. Stale documentation does not replace selectors. No lifecycle observed.
- **XZ06:** Every diff hunk/seven-file proofs; preserve history/11guards/193parents43/58/92,
  M030/65,matrix968/1/969.43/43 K source-config is not fullr01/provider-runtime/M0 acceptance.

## Analyst root recheck/accounting v1.2

XZ01–06 unchanged. Preparations1/2 unsuccessful before source/public QA/plan mutation;
helpers/briefs/failure receipts and histories immutable. Source/current/finalization/
acceptance3. No source packages1/2 or PASS1/2 claimed. Read only actual operation3
allowlist. Immutable accepted Mantle reference1.json span142–232 remains; version
only own artifacts. No new runtime/semantic checks.
