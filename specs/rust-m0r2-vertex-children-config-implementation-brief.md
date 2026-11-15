# Vertex Chat / Messages / Responses — implementation brief v1.1

Analyst: original_plan_contract. Independent tasks
`M0.32.r01.provider-google-vertex-{chat,messages,responses}.config-coverage`,
each active attempt 1/14; VC01–06 apply independently. Coordinator owns only
`specs/rust-m0r2-vertex-children-config-*`, matching evidence, three counter entries,
three leaf rows and notices in the seven current planning documents. Production/tests: NONE.
Pin: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **VC01:** Exact Config fields: headers, generation, providerOptions, http,
  accessToken, auth, baseURL, location, project. OAuth token/auth typed alternatives;
  no Config apiKey. Settings: accessToken, apiKey?:never, baseURL, location, project,
  headers, body plus open protocol options. Chat: OpenAI 15; Responses:
  OpenResponses 14, no declared contextManagement (open keys remain); Messages:
  Anthropic 13. Narrow accepted public nested-shape pointers, including both enabled
  thinking budget spellings without XOR or collision-priority claims.
- **VC02:** All provider IDs google-vertex; distinct route IDs and unchanged model IDs.
  Raw no-base routes have Auth.none and endpoint model guards. Metadata vertex for
  Chat/Responses, anthropic for Messages. configure eagerly builds one route;
  child location fallback global. Chat/Responses fixed global host, v1 project/location
  openapi base; Messages shared host including eu/us REP, v1 anthropic publisher.
  Nullish baseURL override includes empty; latter fails at model guard, not configure.
  Exact paths /chat/completions, /responses, /<id>:streamRawPredict.
- **VC03:** Direct rest before fixed endpoint/auth; compatible reserved descriptor
  controls retain common Route.with semantics. Settings peels token/apiKey/base/body/
  headers/location/project; rest becomes providerOptions only, including Settings auth.
  Explicit direct-vs-Settings nested generation/http/providerOptions contrasts.
  Chat no automatic options. Responses uses raw OpenResponses protocol/httpTransport,
  defaults store:false/encrypted include; no GPT5 helper or built-in compaction.
  Messages deferred body omits model and fixes anthropic_version vertex-2023-10-16;
  header callback anthropic-version 2023-06-01. No serialization executed.
- **VC04:** Defined apiKey including empty rejects first in deliberately untyped inputs,
  own exact Chat/Messages/Responses errors. Ambient GOOGLE_VERTEX_API_KEY unused;
  no Express mode. Project and location nullish chains from shared helper, child global
  fallback. Missing project error before OAuth conflict without base override.
  Defined token/auth conflict, explicit truthy auth, defined empty token and deferred ADC.
  One auth/client-promise definition per eager configure; models share it, separate
  configure/direct Settings calls do not. No SDK/import/token/environment execution.
- **VC05:** Slash wrappers reexport own modules; /gemini remains separate root.
  Native slash loaders project non-key Core credential to accessToken; flat modules
  project it to apiKey, conditional on reaching module. Both key credentials map apiKey.
  Flat modules lack built-in/rewrite aliases but generic @opencode/ai/ loading remains;
  explicit flat Settings accessToken is valid. Distinguish loading and rewrite sets.
  Actual shared Core plugin: default us-central1 versus direct global; regional eu/us
  plugin host versus Messages REP. Generic ingestion remains conditional, not runtime.
- **VC06:** K source contracts only; full r01/M0.32/auth/catalog/wire/runtime remain open.
  Independent public QA and source review; every planning diff hunk and seven per-file
  insertion proofs. Preserve 21 accepted profiles, 11 dirty guards, 193 parents43/58/92,
  M030/65 and matrix968/1/969. No mandatory runtime gap for this bounded K scope.

First failed check/setup/review ends affected attempt; shared setup affects all three.
No real env, credentials, .aws, recordings, network, models, applications or tests.
