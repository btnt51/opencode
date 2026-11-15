# Google/Google Vertex — implementation brief v1.1

Analyst original_plan_contract. Independent M0.32.r01.provider-google.config-coverage and
M0.32.r01.provider-google-vertex.config-coverage,attempt2/14 each,GG01–06 separately. Coordinator
docs/data only specs/rust-m0r2-google-config-*,matching evidence,2counters/leaves/7notices.
Production NONE. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve19profiles/11guards/
193parents43/58/92,M030/65,matrix968/1/969. Firstfailure ends affectedattempt,sharedsetup both.
No imports/config/effects/actualenv/credentials/.aws/recordings/network/models/apps/tests.

GG01: GoogleConfig apiKey/auth/baseURL/headers/generation/providerOptions/http;Settings apiKey/
baseURL/headers/body+Geminioptions/openkeys. VertexConfig adds accessToken/location/project,
Settings accessToken/apiKey/baseURL/location/project/headers/body+Geminioptions/labels/openkeys.
Exact nestedGemini/media/publicpointers. GoogleConfig key string|Redacted<string>|Config,
Settings string;VertexConfig/Settings key/token plainstrings. Explicitauth alternatives separate;
key/auth,token/auth,Settingskey/token conflicts deliberatelyuntyped. Settingsauth onlyrestoptions.

GG02: Googlemodel+image/video/speech/transcription,Vertexrootmodel only. IDs unchanged.
RawGoogle routes[0] gemini base https://generativelanguage.googleapis.com/v1beta,Auth.none,
provider/metadata google. EmptyLLMbase modelguard exact Route.model(gemini) endpointmessage;
media emptybase survives. Media imageinline,videoqueued,speech/transcriptionstream;exact
mode-dependentgenerate/stream/predict/operationpaths. No compact. Vertexraw routes[0] ID
google-vertex-gemini/protocolgemini/metadatavertex lacksbase/Auth.none;raw or configuredempty
base modelguard "Route.model(google-vertex-gemini) requires an endpoint baseURL — configure it on the route first".
Standardmodel path models/<id>,endpoints/ retains prefix;streamGenerateContent?alt=sse.

GG03: Directrest defaults/reservedslots then fixedendpoint/auth. Googlegeneration/options LLM
only;media gets auth/base/headers/http. BothSettings peels connection/body/header,rest only
providerOptions;nestedgeneration/http/providerOptions notroute defaults. CommonHTTP applies
wherecalled. Vertex deferredbody removes serviceTier,filterslabels stringvalues;stringtier
becomes x-vertex-ai-llm-shared-request-type header,no executedserialization.

GG04: Google explicit auth else lazy option→GOOGLE_GENERATIVE_AI_API_KEY failurefallback,
x-goog-api-key. Vertexmodeltime sequence:keyhelperconflict→tunedkeyreject→location/project/
endpoint→OAuthhelper→modelguard. Project explicit→GOOGLE_VERTEX_PROJECT→GOOGLE_CLOUD_PROJECT→
GCP_PROJECT→GCLOUD_PROJECT. Location explicit→GOOGLE_VERTEX_LOCATION→GOOGLE_CLOUD_LOCATION→
VERTEX_LOCATION→us-central1. Host globalstandard,eu/us REP,else regional. Nonemptykey Express;
emptydefinedkey choosesprojectstyleURL butkeyauth;definedkey rejects tuned evenoverride.
Key conflictswith definedtoken/auth;sameexactmessage;token/auth suppressambient GOOGLE_VERTEX_API_KEY.
Baseoverride bypassesrequireProject,evenemptythenmodelguard. Otherwise truthyproject required.
Tunedmodels omitpublishers/google. OAuthpairconflict canbehiddenbyearlierprojecterror,useoverride.
Settingskey/tokenguard first. Explicitauth/token or lazyADC;clientpromise percreateddefinition,
no imports/client/token/env executed. Publish exacterrors/order/emptycards.

GG05: Globalgoogle/google-vertex aliases native roots;/gemini reexportsroot. Vertexcontext
openai-compatible→/chat,vertex/anthropic→/messages separatefutureprofiles. ActualVertexplugin
project/location/template/activation/modelstages;eu/us host simpler than directREP. Conditional
Core ingestion/model/credential precedence only,not registry/ADC/runtime. ChildVertexChat/
Messages/Responses remain independentinventoryrows.

GG06: IndependentQA/semanticreview,EVERYdiffhunk+seven-fileproofs. Sourcecfg only,fullr01/M0.32/
wire/auth/catalog/runtime open. No mandatoryruntimegap forKscope. Technicalclosure providers/
VertexShared/Gemini+media/publictypes/commonroute/auth/Coreplugin/aliases.
