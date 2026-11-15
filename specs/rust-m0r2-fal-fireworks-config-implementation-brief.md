# Fal/Fireworks — implementation brief v1

Analyst original_plan_contract. Independent M0.32.r01.provider-fal.config-coverage and
M0.32.r01.provider-fireworks.config-coverage,Fal attempt1/14; Fireworks attempt2/14,FF01–06 separately. Coordinator
docs/data only specs/rust-m0r2-fal-fireworks-config-*,matching evidence,2counters/leaves/7notices.
Production NONE. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve17profiles/11guards/
193parents43/58/92,M030/65,matrix968/1/969. Firstfailure ends affectedattempt,sharedsetup both.
No imports/config/effects/env/credentials/.aws/recordings/network/models/apps/tests.

FF01: Fal Config apiKey/auth/baseURL/headers/http,no Settings/LLM facade. FalImageOptions
image_size?:extensiblestring known square_hd/square/portrait_4_3/portrait_16_9/landscape_4_3/
landscape_16_9,enable_safety_checker?:boolean;FalVideoOptions duration?:extensiblestring known
4s/6s/8s/5/10;bothopenkeys,request-only. Fireworks LanguageModelOptions,not Config:apiKey/auth/
baseURL/headers/generation/providerOptions/http. Settings apiKey/baseURL/headers/body +OpenAI
options/openkeys. Exact publictype/disposition pointers;matching accepted Generation/HTTP/
OpenAI schemas only. Credentialtypedalternatives vsSettings stringapiKey distinguished.

FF02: Fal provider fal,image/video queuedroutes/protocols fal-images/fal-video,default
https://queue.fal.run,IDretained,deferred submit /${request.model.id} without prefixstripping/
encoding. Token requestID/statusURL/responseURL/cancelURL strings;followuppaths literal token
fields,cancel PUT. Distinguish declarations from transportabsolute/relativeURL resolution.
Emptybase survivesmediamodel,no LLMguard/requestsuccess. Fireworks provider/metadata fireworks,
route fireworks-chat,protocol openai-chat,path /chat/completions,base https://api.fireworks.ai/inference/v1.
Emptybase factory then model ProviderConfigurationError/tag ProviderConfiguration/provider
fireworks/message "Route.model(fireworks-chat) requires an endpoint baseURL — configure it on the route first".

FF03: Both configure{}. Fal namedfields only;selection constructs auth/base/normalizedHTTP.
Deployment→modelHTTP→requestHTTP. Request nativeoptions overlay generatedbody then HTTPbody;
not lifecycle/lowering acceptance. Fireworks directrest before fixedendpoint/auth;reserved
provider/id/providerMetadataKey/transport/compact may affectdescriptors. Preserve metadata/
provider/compactpresence rules. Settings peels apiKey/baseURL/body/headers;rest onlyoptions.
Contrast direct generation.temperature0 vsSettings nestedgeneration/http/providerOptions,
body.new→HTTPnew,no generation or oldHTTPdefaults. Fireworks configuredcompatibility only
supportsPromptCacheKeytrue;no inventedfalseflags/GPT5/store/reasoning/include/verbositydefaults.
Rawroute defaultbase/Auth.none,no automaticconfiguredcompatibility.

FF04: Fal explicit auth else lazy option→FAL_KEY failurefallback,Authorization Key. Fireworks
explicit auth else option→FIREWORKS_API_KEY failurefallback,bearer. Empty/undefined mayfallback.
Fal constructs strategy/HTTP atselection,Fireworks atconfigure;no actualcredentialloads.

FF05: Exact Corecontext fireworks-ai +@ai-sdk/openai-compatible→native fireworks;factoryID
fireworks differs,no globalaliasclaim. Conditionalgeneric Core config/model/template/filter
and commonrewrite proof;no located dedicatedplugin. Fal undeclaredLLMSettingsadapter is
boundary,not import/runtime unavailable. Finite requestvalidation dispositions:Falsizing/edit
classes,video n/durationSeconds/references/frames.last;downstreamrequestcontracts,not configerrors.

FF06: Independent publicQA/semantic review,EVERY diffhunk+seven-file proofs,not equalcounts.
Fullr01/M0.32/auth/catalog/media/wire/runtime stayopen. No mandatoryruntimegap identified.
Technicalclosure providers/Falprotocols/FalQueue/commonmedia/auth/route/HTTP/Core registries.
