# Cloudflare — implementation brief v1.2

Analyst original_plan_contract. Independent tasks M0.32.r01.provider-cloudflare-ai-gateway.config-coverage
and M0.32.r01.provider-cloudflare-workers-ai.config-coverage,attempt1/14 each,CF01–06 separately.
Coordinator docs/data only specs/rust-m0r2-cloudflare-config-*,matching evidence,2counters/leaves/
7notices. Production NONE. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve11profiles/11guards/
193parents43/58/92,M030/65,matrix968/1/969. First failure ends affectedattempt,sharedsetup both.
No imports/config/effects/actualenv/credentials/.aws/recordings/network/models/apps/tests.

CF01: Neither declares Config. LanguageModelOptions and Settings require AtLeastOne(accountId,
baseURL);configure requiresargument. Both include auth/apiKey/headers/generation/providerOptions/
http;Settings named body +OpenAI options/openkeys instead of auth/generation/http defaults.
Gateway adds gatewayApiKey/gatewayId/metadata/cacheTtl/cacheKey/skipCache/collectLog. Metadata
is unknown directly,but Settings intersects to Record<string,string>;consumed as header.
Publish exact fields/nestedtypes. Reuse Mantle reference1 /groups/0/fields/OpenAIOptions,/option_shapes;
Alibaba field-index3 /nested_public_shapes narrowly.

CF02: Truthy baseURL wins;else require truthy accountId,encode in Cloudflare accounts URL.
Errors ProviderConfigurationError/tag ProviderConfiguration/provider correspondingprofile:
"CloudflareAIGateway.configure requires accountId unless baseURL is supplied" or WorkersAI
variant. Direct emptybase+account succeeds;Gateway Settings drops account for defined baseURL
and fails;Workers Settings retains fallback. Truthy nonURL survives model construction.
Gateway originalprefix openai/→Responses unchangedID;anthropic/→Messages replace dots afterprefix
with hyphens;workers-ai/→Chat strip prefix;otherwise Chat unchanged. Provider/metadata
cloudflare-ai-gateway,route IDs responses/messages/chat suffix;paths /responses,/messages,
/chat/completions. Workers route/provider/metadata cloudflare-workers-ai,Chat,ID unchanged.
Raw Gateway routes retain upstream OpenAI/Anthropic bases and Auth.none: undefinedpatch does
not clear base. Raw Workers has no base/Auth.none;model guard throws corresponding exact
"Route.model(cloudflare-workers-ai) requires an endpoint baseURL — configure it on the route first".

CF03: Gateway named fields only:declared generation/reservedextras ignored. Workers directrest
preserved,then endpoint/auth fixed;metadata/provider/compact slots follow Route.with rules.
Settings rest only providerOptions. Gateway headers: supplied gatewayId trimmed or default;
metadata JSON;cacheTtl/skipCache/collectLog String;cacheKey unchanged;explicit headers win.
Base selection precedes metadata encoding. Unknown metadata delegates codec;failure at configure,
no invented class/envelope. Actual malformed codec/runtime downstream. Responses inherits
storefalse/encryptedinclude/endpoint+trigger compact,no GPT5 helper. Chat no storedefault;
Messages no compact,deferred anthropic-version2023-06-01;Cloudflare provider path /messages.

CF04: Explicit auth wins. Gateway gatewayApiKey??apiKey→failurefallback CLOUDFLARE_API_TOKEN→
CF_AIG_TOKEN;empty/failed gatewaykey does not retry apiKey. Workers apiKey→CLOUDFLARE_API_KEY→
CLOUDFLARE_WORKERS_AI_TOKEN→CLOUDFLARE_API_TOKEN. Bearer,loading deferred;construction at configure.

CF05: Gateway context legacy anthropic/openai/openai-compatible/ai-gateway-provider→Gateway;
last also globalalias. Workers context openai-compatible→Workers. Common rewrite overlays/
conditional Core config/model/template/filter. Gateway plugin form: anystring base bypass;
account env||settings,gateway env||gatewayId||legacygateway;ask missing fields. Workers form:
base string or truthy env??account suppresses;emptyenv suppresses configured account. Transform
fixedWorkersID only,base string skips;truthy account exactnativepackage addsaccountId,else
UNENCODED legacybase. Hypothetical bindings/stage projections only.

CF06: Independent documentary QA/semantic review;EVERY diffhunk and seven-file preservation
proofs,not equal counts. Fullr01/M0.32/auth/catalog/wire/runtime stay open. Technicalclosure
provider modules,common auth/endpoint/route,protocols,both Core plugins/aliases/generic chain.
