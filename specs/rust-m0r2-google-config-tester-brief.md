# Google/Google Vertex — public tester brief v1.1

Independent M0.32.r01.provider-google.config-coverage and
M0.32.r01.provider-google-vertex.config-coverage,attempt2/14 each,GG01–06 separately. Planfirst,
await READY/exactoperation/allowlist. Bounded publicread/hash only;no rawsource/implementation
brief/helpers/scripts/introspection/imports/API/env/credentials/.aws/recordings/network/models/
apps/tests/edits. Firstfailure STOPaffectedleaf,sharedsetupboth. SourceK,Nunobserved.

GG01: GoogleConfig apiKey/auth/baseURL/headers/generation/providerOptions/http;SettingsapiKey/
baseURL/headers/body+Geminioptions/openkeys. VertexConfig adds accessToken/location/project;
Settings key/token/baseURL/location/project/headers/body+Geminioptions/labels/openkeys.
GoogleConfig key string|Redacted<string>|Config,Settings string;Vertexkeys/tokens plainstrings.
Credentialalternatives explicit;conflict specimens key/auth,token/auth,Settingskey/token untyped.
Settingsauth isrestoptions,notstrategy. Geminioptional cachedContent:string,safetySettings:
{category:string,threshold:string}[],serviceTier:string,thinkingConfig:{thinkingBudget?:number,
includeThoughts?:boolean,thinkingLevel?:string}. Vertexlabels:stringrecord. Mediaoptional/openkeys:
image imageSize/thinkingLevel:string,includeThoughts:boolean;video personGeneration:string;
speechtemperature/seed:number,speechConfig.multiSpeakerVoiceConfig.speakerVoiceConfigs array
{speaker:string,voiceConfig:{prebuiltVoiceConfig:{voiceName:string}}};transcription
 audioTranscriptionConfig {mode?:string,customVocabulary?:string[],languageCodes?:string[]}.
Exactpublicdecl/commonGenerationHTTPpointers required,no strict runtimevalidation inferred.

GG02/03: Google default https://generativelanguage.googleapis.com/v1beta,provider/metadata google,
LLMroute/protocolgemini,/models/<id>:streamGenerateContent?alt=sse,rawno-opauth,configuredkey.
EmptyLLMbase ProviderConfigurationError/tagProviderConfiguration/providergoogle/message
"Route.model(gemini) requires an endpoint baseURL — configure it on the route first";
empty mediabase survives. image google-images inline,/models/<id>:generateContent;video
 google-video queued,/models/<id>:predictLongRunning,followup/<operation>;speech/transcription
 google-speech/google-transcription stream,generateContent or streamGenerateContent?alt=sse.
Config generation/options onlyLLM,notmedia. BothSettingsnestedgeneration/http/providerOptions
stayoptions,body→HTTP. Directreservedslots contrasts required,endpoint/authfixed. Nocompact.
Vertexrootmodel only,IDgoogle-vertex-gemini/protocolgemini/metadatavertex. Rawroutes[0] lacksbase/
no-opauth;raw or configuredemptybase sameProviderConfigurationError/tagProviderConfiguration/
providergoogle-vertex/message "Route.model(google-vertex-gemini) requires an endpoint baseURL — configure it on the route first".
Standardmodels/ vs endpoints/ path;labelsstringvaluesonly,serviceTierremovedbody→stringheader.

GG04: Hypotheticalproject explicit→GOOGLE_VERTEX_PROJECT→GOOGLE_CLOUD_PROJECT→GCP_PROJECT→GCLOUD_PROJECT;
location explicit→GOOGLE_VERTEX_LOCATION→GOOGLE_CLOUD_LOCATION→VERTEX_LOCATION→us-central1.
Projectp/locationus-central1/no key→https://us-central1-aiplatform.googleapis.com/v1beta1/projects/p/locations/us-central1/publishers/google;
tuned omits publishers/google.Globalhost aiplatform.googleapis.com;eu/us aiplatform.eu.rep.googleapis.com/
aiplatform.us.rep.googleapis.com.Nonemptykey→https://aiplatform.googleapis.com/v1/publishers/google.
Override wins;emptyoverride bypassesprojectURL thenmodelguard.Token/auth suppressambient
GOOGLE_VERTEX_API_KEY.Emptydefinedkey stilltunedreject/keyauth,butdefaultURLrequiresproject.
VertexProviderConfigurationError/tagProviderConfiguration/providergoogle-vertex messages:
"Google Vertex apiKey cannot be combined with accessToken or auth";
"Google Vertex tuned models do not support Express Mode API keys";
"Google Vertex requires a project when baseURL is not configured";
"Google Vertex accessToken cannot be combined with auth".
Settingskey/tokenguard first,useoverride toisolateOAuthconflict;earliererrors precedemodelguard.
ADC/import/token deferred,never executed.

GG05/06: ExactCorealiases/wrapperboundaries,conditionalprecedence,Vertexplugin template/activation/
modelcards. Plugineu/us hosts differfromdirectREPhelper;separatechildprofiles notacceptedhere.
EVERYdiffhunk+seven-fileproofs;preserve19profiles/11guards/history/193parents43/58/92,M030/65,
matrix968/1/969. Independentverdicts,fullr01/M0.32/runtime remainopen.
