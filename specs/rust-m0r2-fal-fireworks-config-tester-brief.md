# Fal/Fireworks — public tester brief v1

Independent M0.32.r01.provider-fal.config-coverage and M0.32.r01.provider-fireworks.config-coverage,
Fal attempt1/14; Fireworks attempt2/14,FF01–06 separately. Planfirst,await READY/exact publicoperation/allowlist.
Bounded read/hash only;no rawsource/implementationbrief/helpers/scripts/introspection/imports/
API/env/credentials/.aws/recordings/network/models/apps/tests/edits. Firstfailure STOP affectedleaf,
sharedsetup both. SourceK,N unobserved.

FF01: Fal Config apiKey/auth/baseURL/headers/http,no Settings/LLM facade. Requestoptions
image_size?:string known square_hd/square/portrait_4_3/portrait_16_9/landscape_4_3/landscape_16_9;
enable_safety_checker?:boolean;video duration?:string known4s/6s/8s/5/10. Bothopenkeys,not
closedstringvalidation. Fireworks LanguageModelOptions,not Config:apiKey/auth/baseURL/headers/
generation/providerOptions/http. Settings apiKey/baseURL/headers/body +OpenAI options/openkeys:
store/metadata/safetyIdentifier/streamOptions/topLogprobs/reasoningEffort/reasoningSummary/include/
textVerbosity/serviceTier/truncation/allowedTools/maxToolCalls/parallelToolCalls/contextManagement.
Exact Mantle reference1 /groups/0/fields/OpenAIOptions,/groups/0/fields/option_shapes;Alibaba
field-index3 /nested_public_shapes Generation/HTTP. Require credentialalternatives/HTTPtypes.

FF02: Fal IDs unchanged,provider fal,queued image/video routes/protocols fal-images/fal-video,
default https://queue.fal.run;explicitbase wins nullishly,emptybase survivesmodel. Model fal-ai/fixture
→deferred submit /fal-ai/fixture,no prefixnormalization. Token requestID/statusURL/responseURL/
cancelURL:string;followup pathprojections equal correspondingfields,cancel PUT. AbsoluteHTTP(S)
vsrelativepath transportresolution separate;no pollingexecution.
Fireworks fixture provider/metadata fireworks,route fireworks-chat/protocol openai-chat,
base https://api.fireworks.ai/inference/v1,path /chat/completions. Emptybase factory thenmodel
ProviderConfigurationError/tag ProviderConfiguration/provider fireworks/message
"Route.model(fireworks-chat) requires an endpoint baseURL — configure it on the route first".

FF03: Both configure{}. Fal extraConfig generation/providerOptions/provider/id/endpoint ignored.
SelectorHTTPnormalization,Deployment→modelHTTP→requestHTTP. Requestoption/bodyprojections downstream.
Fireworks direct generation.temperature0 is default. Settings {generation:{temperature:0},
http:{body:{old:1}},providerOptions:{marker:1},body:{new:1}}→HTTPnew1 and three nestedentries
insideoptions,no generation temperature0/oldHTTPdefault. Direct reserved provider/id/metadata/
transport/compact mayaffectdescriptors,endpoint/auth fixed;Settings counterparts onlyoptions.
Configuredcompatibility only supportsPromptCacheKeytrue,no inventedfalseflags/GPT5defaults.
Rawroute defaultbase/no-opauth,no automaticconfiguredcompatibility.

FF04: Fal optionfailure→FAL_KEY,Authorization Key;Fireworks optionfailure→FIREWORKS_API_KEY,
bearer. Explicitauth wins,empty/undefined mayfallback,credentialsdeferred. No actualloads.

FF05/06: Exactcontext fireworks-ai +@ai-sdk/openai-compatible→native Fireworks,factoryID fireworks;
no globalaliasclaim. Fal no declaredLLMadapter is boundary,not importfailure. Scopedrequest
validationdispositions requiredwithout runtimeacceptance. Independentverdicts,EVERYdiffhunk+
seven-file proofs. Preserve17profiles/11guards/history/193parents43/58/92,M030/65,matrix968/1/969.
Fullr01/M0.32/runtime remainopen.
