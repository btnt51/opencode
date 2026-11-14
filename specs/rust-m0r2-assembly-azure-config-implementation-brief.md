# AssemblyAI/Azure — implementation brief v1.1

Analyst original_plan_contract. Tasks M0.32.r01.provider-assemblyai.config-coverage and
M0.32.r01.provider-azure.config-coverage,independent attempt1/14/cards/verdicts.
AAZ01–06 apply separately. Coordinator docs/data only: specs/rust-m0r2-assembly-azure-config-*,
matching evidence,2counters/rows/shortnotices. Production NONE. Pin
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve11guards/prior5profiles/193parents
43/58/92,M030/65,matrix968/1/969. First failure ends affectedattempt,sharedsetup both.
No imports/config/effects/API/actualenv/credentials/.aws/recordings/network/models/tests.

AAZ01: AssemblyAI Config apiKey/auth/baseURL/headers/http; no Settings/LLM model/generation/
Config providerOptions. Transcription options keyterms_prompt,punctuate,format_text,
disfluencies,filter_profanity,temperature,speaker_options,language_detection_options,
speech_models + openkeys; full nested public shapes/pointers required.
Azure Config=LanguageModelOptions resourceName/baseURL/apiKey/auth/apiVersion/queryParams/
useDeploymentBasedUrls/headers/generation/providerOptions/http; AtLeastOne(resourceName,baseURL).
Settings independently requires location; named fields resourceName/baseURL/apiKey/
apiVersion/queryParams/useDeploymentBasedUrls/headers/body + OpenAI options/openkeys.
Publish exact common Generation/HTTP/OpenAI nested schema bindings,not wrong media inheritance.

AAZ02: AssemblyAI provider assemblyai,queued route/protocol assemblyai-transcription,
selector transcription("universal-3-5-pro"),ID preserved. Default base https://api.assemblyai.com;
EU/explicit wins nullishly,empty retained. Paths start /v2/transcript,upload /v2/upload,
status/result /v2/transcript/<transcriptID>,deferred downstream. configure() defaults{};
selector chooses base,constructs lazy auth,normalizes HttpOptions,composes headers.
Azure provider/metadata azure; default model/responses azure-openai-responses/openai-responses,
chat azure-openai-chat/openai-chat. Resource trims; fixture→https://fixture.openai.azure.com/openai.
Trim trailing base slashes. Nondeployment Azure host adds /v1; deployment appends
/deployments/<modelID>. Explicit non-Azure/nondeployment base retained,queryParams only.
Other branches query {api-version:apiVersion??v1,...queryParams}. Model ID unchanged;
Chat compatibility supportsPromptCacheKey:true. Wrapper/root/chat/responses distinctions.

Azure configure(input) requires argument,no default; location required by type. Untyped
configure({}) returns factory but selecting model reaches missing resourceName.trim and
TypeError. Missing-location Settings instead ProviderConfigurationError/tag
ProviderConfiguration/provider azure/message "Azure requires resourceName or baseURL".
Empty/non-URL explicit base,deployment off→selector URL TypeError. Empty base,deployment
on→relative /deployments/m retained at model construction,no request-success claim.

AAZ03: AssemblyAI ignores unlisted/reserved Config keys; no RoutePatch dispatch.
HTTP merge order deploymentheaders→modelHTTP→requestHTTP,normalization at selector.
Azure defaults-rest applied AFTER endpoint/auth: extra endpoint/id/provider/metadata/
transport/compact may alter descriptor; connection/auth/version/query removed. Settings
peels apiKey/apiVersion/baseURL/body/headers/queryParams/resourceName/useDeploymentBasedUrls;
rest only providerOptions. Contrast resourceName fixture,generation.temperature0,http.old,
providerOptions.marker,body.new: HTTP new,three nested options,no generation temperature0.
Responses store:false/include encrypted,Chat store:false; eligible GPT5 medium/auto/include,
excludes gpt-5-chat/pro,no autoverbosity,explicit options win. Endpoint compact distinct from trigger.

AAZ04: AssemblyAI explicit auth else lazy option→ASSEMBLYAI_API_KEY failurefallback,
raw authorization value,no Bearer prefix. Azure explicit auth else remove authorization,
lazy option→AZURE_OPENAI_API_KEY fallback into api-key. Empty/missing failures deferred.
AssemblyAI construction at transcription; Azure endpoint/auth at selection. No credential load.

AAZ05: AssemblyAI native LLM mapping/modelSettings N/A,not inherited. Azure legacy
@ai-sdk/azure→responses;useCompletionUrls true→chat. Actual plugin resource precedence:
nonblank configured resourceName→fallback→hypothetical AZURE_RESOURCE_NAME→
AZURE_COGNITIVE_SERVICES_RESOURCE_NAME; both placeholders expand in baseURL.
Plugin defaultWS eligibility: exact @opencode/ai/providers/azure/responses, deployment!==true,
apiVersion undefined/v1,baseURL nonstring or case-insensitive
^https://[^/]+\.openai\.azure\.com(?:/|$). Eligible transport=existing??websocket.
Channel predicate actual URL: HTTPS,hostname suffix .openai.azure.com,pathname suffix
/openai/v1/responses,first api-version value v1; remove api-version for channel URL.
Cards must separate predicates: plugineligible+querypreview→channelno; apiVersionpreview
+queryv1→pluginno/channelyes;customgateway bothno;existinghttp stayshttp. Capability≠use.
Reuse generic Core config/model/template/filter only conditionally; Entra CLI lifecycle,
az availability/login/token/cache/hooks remain downstream and unexecuted.

AAZ06: independent documentaryQA PASS/source reviewCLEAR required; full finite sourceconfig
only. Exact public declarations,expected cards,source identities and real gap records.
No fullprovider/r01/M0.32/auth lifecycle/catalog/wire/media execution acceptance.
