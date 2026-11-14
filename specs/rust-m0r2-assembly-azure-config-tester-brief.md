# AssemblyAI/Azure — public tester brief v1.1

Tasks M0.32.r01.provider-assemblyai.config-coverage and
M0.32.r01.provider-azure.config-coverage,independent attempt1/14 and AAZ01–06 verdicts.
Plan first,await READY/exactallowlist. Bounded standard read/hash only;no rawsource/
helpers/programs/validators/imports/config/effects/API/actualenv/credentials/.aws/
recordings/network/models/application tests/edits. First failure STOP/report affectedtask;
sharedsetup affects both. All expectations source-K,not observed execution.

AAZ01: AssemblyAI Config apiKey/auth/baseURL/headers/http,no Settings/LLM model/generation
or Config providerOptions. Optional request options keyterms_prompt:string[],punctuate/
format_text/disfluencies/filter_profanity:boolean,temperature:number,speaker_options
{min_speakers_expected?:number,max_speakers_expected?:number},language_detection_options
{expected_languages?:string[],fallback_language?:string,code_switching?:boolean},
speech_models:string[],plus openkeys. Request options are not Config defaults.
Azure Config resourceName/baseURL/apiKey/auth/apiVersion/queryParams/useDeploymentBasedUrls/
headers/generation/providerOptions/http; Settings resourceName/baseURL/apiKey/apiVersion/
queryParams/useDeploymentBasedUrls/headers/body + OpenAI options/openkeys. Both require
resourceName or baseURL. Headers/query are stringrecords,deployment boolean.
Generation maxTokens/temperature/topP/topK/frequencyPenalty/presencePenalty/seed/stop;
HTTP body/headers/query. OpenAI fields store/metadata/safetyIdentifier/streamOptions/
topLogprobs/reasoningEffort/reasoningSummary/include/textVerbosity/serviceTier/truncation/
allowedTools/maxToolCalls/parallelToolCalls/contextManagement. Require matching public
nested schema pointers including streamOptions.includeObfuscation,allowedTools.toolNames/
mode,compaction thresholds; no actual validation.

AAZ02: AssemblyAI transcription universal-3-5-pro preserves ID,provider assemblyai,
queued route/protocol assemblyai-transcription. Base https://api.assemblyai.com,explicit
https://api.eu.assemblyai.com wins;empty retained. Paths start /v2/transcript,upload
/v2/upload,status/result /v2/transcript/<transcriptID>. configure() uses{},selection
builds auth/normalized HTTP/headers;no credential load,URL request/poll or LLM guard.
Azure default/responses azure-openai-responses/openai-responses,/responses;Chat
azure-openai-chat/openai-chat,/chat/completions;provider/metadata azure,IDunchanged.
resourceName " fixture ",model m→base https://fixture.openai.azure.com/openai/v1,
query api-version=v1. Deployment→https://fixture.openai.azure.com/openai/deployments/m.
apiVersion preview + queryParams {api-version:custom,x:1}→query custom/x1. Explicit
non-Azure base offmode→trimmed supplied base,only queryParams;onmode→append /deployments/m,
include version query. Headers remain independent,queryParams override version key.
Empty explicit base offmode→selector-time URL TypeError;onmode→base /deployments/m,
no request-success claim. Non-URL base offmode likewise TypeError.
Configure requires argument/no default. Untyped configure({}) yields factory then
selector TypeError on absent resourceName.trim. Missing-location Settings instead
ProviderConfigurationError/tag ProviderConfiguration/provider azure/message
"Azure requires resourceName or baseURL". Missing location is not typed-valid.

AAZ03: AssemblyAI ignores extra Config generation/providerOptions/reserved slots;
HTTP merge deploymentheaders→modelHTTP→requestHTTP. Azure Settings input
{resourceName:"fixture",generation:{temperature:0},http:{body:{old:1}},providerOptions:{marker:1},body:{new:1}}
yields HTTP new1,three nested generation/http/providerOptions values as providerOptions,
no generation temperature0/old HTTP default. Direct Config generation.temperature0 is
route default. Extra direct endpoint/provider/id/metadata/transport/compact may alter
descriptor;Settings extras remain options. Azure Responses store:false/encrypted include,
Chat store:false;eligible GPT5 medium effort/auto summary/encrypted include,gpt-5-chat/pro
excluded,explicit store/include wins,no autoverbosity. Endpoint compaction≠trigger support.

AAZ04: AssemblyAI explicit auth else lazy apiKey→ASSEMBLYAI_API_KEY fallback into raw
authorization,no Bearer prefix. Azure explicit auth else remove authorization then lazy
apiKey→AZURE_OPENAI_API_KEY fallback into api-key. Empty/missing mayfaildeferred;no loads.

AAZ05: AssemblyAI LLM integration N/A. Azure @ai-sdk/azure→responses;useCompletionUrls true→chat.
Resource priority nonblank configured→fallback→hypothetical AZURE_RESOURCE_NAME→
AZURE_COGNITIVE_SERVICES_RESOURCE_NAME;both placeholders expanded in baseURL.
Plugineligible iff exact @opencode/ai/providers/azure/responses,deployment!==true,
apiVersion absent/v1,baseURL nonstring or case-insensitive
^https://[^/]+\.openai\.azure\.com(?:/|$). Eligible transport existing??websocket.
Channeleligible iff actual URL HTTPS,host ends .openai.azure.com,path ends
/openai/v1/responses,first api-version=v1;channel URL deletes api-version.
Required boundaries: standard eligible settings+standardv1URL→bothyes;querypreview with
plugineligible settings→channelno;apiVersionpreview overriddenqueryv1→pluginno/channelyes;
customgateway→bothno;eligibleexistinghttp→http retained. No successfulWebSocket claim.
Require conditional generic config/model/template/filter evidence; Entra CLI lifecycle
availability/login/token/cache/hooks unqualified,no az commands.

AAZ06: preserve5priorprofiles/history/11guards,counts43/58/92,M030/65,matrix968/1/969.
Independent QA/source review; acceptance source-config components only,not auth lifecycle/
catalog/wire/media/runtime/allr01/M0.32.
