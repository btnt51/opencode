# Vertex Chat / Messages / Responses — public tester brief v1.1

Independently validate VC01–06 for tasks
`M0.32.r01.provider-google-vertex-{chat,messages,responses}.config-coverage`,
each attempt1/14. This is documentary public-contract QA, not application testing.
Read the exact public operation allowlist; return plan first and await READY.

- **VC01:** Config has headers/generation/providerOptions/http/accessToken/auth/baseURL/
  location/project, all optional; token/auth alternatives. Settings has token, apiKey?:never,
  baseURL/location/project/headers/body and open protocol options. Chat declares15 OpenAI
  fields, Responses14 OpenResponses fields without declared contextManagement, Messages13
  Anthropic fields. Check exact nested types against named public authorities.
  Thinking permits the two enabled budget forms; no strict XOR/both-alias priority claim.
- **VC02:** Provider google-vertex, route IDs google-vertex-chat/messages/responses,
  metadata vertex/anthropic/vertex; model ID unchanged. Raw routes have no base and no-op
  auth. Raw or configured-empty model error is ProviderConfigurationError, tag
  ProviderConfiguration, provider google-vertex, exact message:
  `Route.model(<route-id>) requires an endpoint baseURL — configure it on the route first`.
  configure is eager; location defaults global. With project p, Chat/Responses base is
  `https://aiplatform.googleapis.com/v1/projects/p/locations/global/endpoints/openapi`.
  Their eu/us location still uses the global host. Messages base is
  `https://aiplatform.googleapis.com/v1/projects/p/locations/global/publishers/anthropic/models`;
  eu/us host is aiplatform.<location>.rep.googleapis.com; other regions use regional host.
  Paths /chat/completions, /responses, /<id>:streamRawPredict. Overrides include empty.
- **VC03:** Direct Config preserves generation/http/providerOptions defaults and compatible
  extra descriptor controls before fixed endpoint/auth. Settings maps body to HTTP body,
  headers to deployment headers and rest only to providerOptions, including nested
  generation/http/providerOptions/auth. Check explicit contrasting examples.
  Chat no injected options; Responses raw OpenResponses transport with store:false and
  include:[reasoning.encrypted_content], no GPT5 defaults or built-in compaction.
  Messages source projection removes body model, fixes anthropic_version vertex-2023-10-16,
  and declares header anthropic-version 2023-06-01. No callback/serialization observed.
- **VC04:** Defined apiKey including empty rejects first, even without project:
  `Google Vertex Chat/Messages/Responses does not support API keys` (own API name).
  Same error class/tag/provider as above. Ambient GOOGLE_VERTEX_API_KEY unused.
  Project explicit→GOOGLE_VERTEX_PROJECT→GOOGLE_CLOUD_PROJECT→GCP_PROJECT→GCLOUD_PROJECT;
  location explicit→GOOGLE_VERTEX_LOCATION→GOOGLE_CLOUD_LOCATION→VERTEX_LOCATION→global.
  Nullish selection retains empty. Without override, falsy project fails at configure:
  `Google Vertex requires a project when baseURL is not configured`.
  Deliberately untyped token+auth with base override fails:
  `Google Vertex accessToken cannot be combined with auth`; project error comes first
  without override. Explicit truthy auth, defined token (even empty), otherwise deferred ADC.
  ADC client promise is shared within one configured factory, separate across factories/
  Settings model calls. All env examples synthetic; ADC remains unobserved.
- **VC05:** Slash wrappers have built-in loading entries and non-key credential accessToken
  projection. Flat google-vertex-chat/messages/responses modules project non-key credentials
  to apiKey, conditional on loading; generic loading remains possible despite missing
  built-in/rewrite aliases. Key credentials project apiKey in both spellings. Explicit
  flat callers may supply accessToken. Legacy mappings select /chat or /messages;
  root and /gemini are separate. Core plugin default us-central1 differs from direct global;
  plugin eu/us host differs from direct Messages REP. Check conditional boundaries only.
- **VC06:** K only, N unobserved. Every zero-context planning diff hunk plus all seven file
  insertion proofs; notices/three leaves only. Preserve parents43/58/92, M030/65,
  matrix968/1/969, historical results and independent budgets. Target24/43 source profiles
  only after all three gates; full r01/M0.32/runtime remain open.

Public metadata/read/hash only, exact allowlist. Raw sources, full catalog/type index and
full original/proposed planning files: hash-only. No production search, helpers, imports,
introspection, validators, env/credentials, network, models, apps/tests or edits.
First failed check/read stops affected leaf; shared setup affects all three.
