# Compatible Chat / Responses — public tester brief v1.2

Independently OC01–06 for `M0.32.r01.provider-openai-compatible.config-coverage` and
`M0.32.r01.provider-openai-compatible-responses.config-coverage`, each attempt1/14.
Plan first, await READY. Public metadata read/hash only, exact allowlist/authority spans,
one bounded output/call. Navigation sizes are hints; actual truncation/read failure or
defect STOP. No scripts/imports/API/config/env/credentials/network/models/apps/tests/edits.

- **OC01:** Chat exports neither Config nor LanguageModelOptions; configure accepts
  provider/baseURL/apiKey/auth/headers/generation/providerOptions/http. Responses exports
  Config with those fields. BaseURL and configure argument required. Settings provider/
  baseURL/apiKey/headers/body plus open options. Chat15: store/metadata/safetyIdentifier/
  streamOptions/topLogprobs/reasoningEffort/reasoningSummary/include/textVerbosity/serviceTier/
  truncation/allowedTools/maxToolCalls/parallelToolCalls/contextManagement. Responses14
  excludes declared contextManagement. Exact nested schemas, Generation/HTTP and typed
  credential alternatives; unknown key openness is not wire support or validation PASS.
- **OC02:** Default factory ID openai-compatible. Custom provider fixture and valid base
  gives factory/model provider and metadata fixture, model ID unchanged. Raw routes lack
  provider/base; metadata openai for openai-compatible-chat/openai-chat and openresponses
  for openai-compatible-responses/open-responses, no-op auth. Paths /chat/completions,
  /responses. Metadata: non-nullish explicit override wins; otherwise it changes to the provider
  string only if that differs from the previous provider string. Literal provider
  "undefined" retains raw metadata openai/openresponses; default and fixture cases match
  selected identity. Literal "undefined" is not an omitted value.
  Empty or untyped omitted base creates factory; model then gives
  ProviderConfigurationError/tag ProviderConfiguration/provider selected identity,
  message `Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first`.
  Empty provider with valid base creates empty-ID factory; model gives ordinary Error
  `Route.model(<route-id>) requires a provider`, before endpoint check. No eager URL
  validation claim for nonempty invalid URL. Raw no-provider error precedes base error.
- **OC03:** Direct generation.temperature0 is default. Settings baseURL plus nested
  generation/http/providerOptions and body:new1 yields HTTP body new1, three nested
  entries inside providerOptions, no temperature0 generation or old HTTP default.
  Headers become deployment/HTTP defaults. Direct compatible extra id/metadata/transport/
  compact may affect descriptors; selected provider/base/auth keep their controls,
  extra endpoint loses. Settings extras only options. No facade compatibility override;
  raw mapped model input is separate. Chat no store defaults; Responses store:false/
  include:[reasoning.encrypted_content], HTTP, no compaction/GPT5 defaults. Explicit
  providerOptions overlay inherited defaults.
- **OC04:** Explicit auth wins; otherwise apiKey-only bearer, no automatic environment
  fallback. Missing/empty credentials remain deferred, not eagerly key-required.
  Provider export is descriptor, not preconfigured factory. No credential loads observed.
- **OC05:** Global Chat alias/context limits. Injection only if target settings exist,
  replacement is exact native Chat root and original specifier outside recognized-native
  rewrite set; canonical when non-nullish, otherwise providerID. Not sole Core identity
  rule. Common rewrite removals and target-overlay precedence only applicable paths.
  Separate key-auth predicate (Chat root yes, both Responses spellings no), generic
  non-AISDK settings filtering independent of predicate, loading (Chat builtin, Responses
  generic), credential apiKey projection and rewriting. No import success/failure observed.
  Historical terminology may be clarified without rewriting accepted evidence.
- **OC06:** Every diff hunk/seven-file proofs; independent verdicts, preserve histories/
  11guards,30priorprofiles,parents43/58/92,M030/65,matrix968/1/969. Target32/43 after gates;
  full r01/M0.32/runtime open. Raw sources/catalog/typeindex/full plans hash-only.

No production search/implementation briefs/helpers/programs/validators/introspection;
exact provided manifest once after required reads, report actual exit/applicability.
