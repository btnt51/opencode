# Compatible Chat / Responses — implementation brief v1.2

Analyst original_plan_contract. Independent tasks
`M0.32.r01.provider-openai-compatible.config-coverage` and
`M0.32.r01.provider-openai-compatible-responses.config-coverage`, each attempt1/14,
OC01–06 separately. Coordinator docs only `specs/rust-m0r2-compatible-config-*`,
matching evidence/two counters/leaves/seven notices. Production/tests NONE. Pin
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **OC01:** Chat configure uses private structural GenericModelOptions, no exported
  Config/LanguageModelOptions. Responses exports Config. Fields provider/baseURL/
  apiKey/auth/headers/generation/providerOptions/http; baseURL required, provider
  optional, typed key/auth alternatives. Settings provider/baseURL/apiKey/headers/body
  plus open protocol options. Chat OpenAI15, Responses OpenResponses14 without declared
  contextManagement. Exact nested public types/common Generation/HTTP; no equivalence.
- **OC02:** Both default factory IDs openai-compatible; provider nullishly selected.
  Raw routes no provider/base, Auth.none, metadata openai/openresponses. Configured
  metadata uses Route rule: non-nullish explicit override wins; else defined provider whose
  string differs from previous provider changes metadata, otherwise previous metadata stays.
  Literal provider "undefined" retains raw metadata, since previous provider is undefined.
  Chat route/protocol openai-compatible-chat/openai-chat,/chat/completions; Responses
  openai-compatible-responses/open-responses,/responses. No eager base check: untyped
  omitted base or typed empty gives factory, model endpoint guard later. Empty provider
  retained then ordinary missing-provider Error before endpoint guard. Nonempty invalid
  URL remains descriptor until rendering. Model IDs unchanged.
- **OC03:** Direct rest before selected provider/fixed endpoint/auth; compatible extra
  id/metadata/transport/compact may affect descriptors, extra endpoint cannot override
  base. No facade compatibility override; raw mapped-model compatibility separate.
  Settings peels provider/apiKey/baseURL/body/headers; rest only options, including
  nested generation/http/providerOptions and descriptor controls. Copy headers/body.
  No GPT5 helper. Chat no store defaults; Responses raw store:false/encrypted include,
  HTTP transport, no compaction. Explicit options merge over inherited defaults.
- **OC04:** Required configure argument, no default; provider export is id/configure
  descriptor. Explicit auth wins, otherwise optional apiKey bearer with [] fallback list.
  No ambient fallback, no eager key requirement. Empty/missing key deferred failure;
  explicitly supplied Config secret may perform its own later lookup, not facade fallback.
- **OC05:** Global @ai-sdk/openai-compatible→Chat unless context override applies.
  Rewrite provider injection requires existing target.settings, exact replacement native
  Chat root, original specifier outside recognized-native rewrite set; value canonical??
  providerID. Not universal or sole identity mechanism. Removals headers/extraBody/
  useCompletionUrls/appName/appUrl/api_keys/compatibility and target overlay precedence
  only recognized rewrites. Chat builtin loader; neither Responses spelling builtin,
  generic @opencode/ai/ loading remains, no import-failure inference; slash reexports flat.
  usesAPIKeyAuth is credential-related predicate (Chat root yes, Responses no), not
  native classification/filter eligibility. All resolvable non-AISDK modules get generic
  Provider.nativeSettings independently; both credential projections use apiKey. No dedicated
  compatible config plugin. Clarify historical loose “native classification” wording in
  current reconciliation; preserve immutable accepted artifacts, no behavior change.
- **OC06:** Independent public QA/source review, every hunk/seven-file proofs. Preserve
  30profiles/11guards/193parents43/58/92,M030/65,matrix968/1/969; target32 after gates.
  K only/full r01/M0.32/runtime open, no mandatory runtime gap for bounded component.
  One bounded output/read, navigation hints only; first actual failure/truncation ends
  affected attempt, shared setup both. No eval/imports/config/effects/actualenv/credentials/
  recordings/network/models/apps/tests.
