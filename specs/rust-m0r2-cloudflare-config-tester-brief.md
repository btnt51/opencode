# Cloudflare — public tester brief v1.2

Independent tasks M0.32.r01.provider-cloudflare-ai-gateway.config-coverage and
M0.32.r01.provider-cloudflare-workers-ai.config-coverage,attempt1/14 each,CF01–06 separately.
Planfirst,await READY/exact public operation/allowlist. Bounded read/hash only;no rawsource/
implementation brief/helpers/scripts/introspection/imports/API/env/credentials/.aws/recordings/
network/models/apps/tests/edits. First failure STOP affectedleaf;sharedsetup both. SourceK,N unobserved.

CF01: Neither declares Config. LanguageModelOptions requires accountId or baseURL,no configure
defaultarg. Both apiKey/auth/headers/generation/providerOptions/http. Settings body +OpenAI
options/openkeys. Gateway extras gatewayApiKey/gatewayId/metadata/cacheTtl/cacheKey/skipCache/
collectLog. GatewayId/cacheKey string,cacheTtl number,skipCache/collectLog boolean;directmetadata
unknown,typedSettings metadata Record<string,string>. Credentials declared string/redacted/config;
Settings keys strings. Exact common schemas Alibaba field-index3 /nested_public_shapes;Mantle
reference1 /groups/0/fields/OpenAIOptions,/groups/0/fields/option_shapes (exact paths in operation).

CF02: Truthy base wins;otherwise account a/b→https://api.cloudflare.com/client/v4/accounts/a%2Fb/ai/v1.
Missing/empty both→ProviderConfigurationError/tag ProviderConfiguration/provider correspondingprofile,
message "CloudflareAIGateway.configure requires accountId unless baseURL is supplied" or
"CloudflareWorkersAI.configure requires accountId unless baseURL is supplied". Direct emptybase
+account a succeeds;Gateway Settings sameinput fails;Workers Settings succeeds. Truthy nonURL
retained in descriptor,no eager URLvalidation.
Gateway openai/x→Responses/IDopenai/x;anthropic/claude.1→Messages/IDanthropic/claude-1;
workers-ai/x→Chat/IDx;x→Chat/IDx. Paths /responses,/messages,/chat/completions,provider/metadata
cloudflare-ai-gateway,corresponding routeIDs. Workers alwaysChat/unchangedID/provider/metadata
cloudflare-workers-ai. Raw Gateway responsesRoute/Chat route retain https://api.openai.com/v1;
messagesRoute retains https://api.anthropic.com/v1;all no-op auth. Configured factory replaces
base/auth. Raw Workers route has no base/no-op auth;model fixture throws ProviderConfigurationError/
tag ProviderConfiguration/provider cloudflare-workers-ai/message "Route.model(cloudflare-workers-ai)
requires an endpoint baseURL — configure it on the route first". Descriptor expectations only.

CF03: Gateway direct generation/reservedextras ignored;Workers direct generation isdefault and
reserved provider/id/metadata/transport/compact mayaffect descriptors,endpoint/auth fixed.
Settings nested generation/http/providerOptions only options. Gateway supplied gatewayId blank→
cf-aig-gateway-id default;absent→none. metadata undefined→none,null→textnull,1→text1,false→textfalse,
string fixture→JSONquotedfixture,{x:"1"}→{"x":"1"}. {x:1} only direct/untypedSettings example.
Unencodable values mayfail at configure,no exacterror envelope or executionclaim. cacheTtl0,
skipCachefalse,collectLogtrue→strings0/false/true;cacheKey unchanged;explicitheaders win.
Responses storefalse/encryptedinclude,endpoint+triggercompact;no GPT5 helper defaults.
Chat no storedefault;Messages nocompact,deferred versionheader2023-06-01 and /messages.

CF04: Explicitauth wins. Gateway gatewayApiKey??apiKey→CLOUDFLARE_API_TOKEN→CF_AIG_TOKEN on
failure,no return to apiKey. Workers apiKey→CLOUDFLARE_API_KEY→CLOUDFLARE_WORKERS_AI_TOKEN→
CLOUDFLARE_API_TOKEN. Bearer,credentials deferred,no actual reads.

CF05: Verify contextual/globalaliases and conditionalcommon Core proof. Gateway form bypass
anystring baseURL;otherwise account env||settings,gateway env||gatewayId||legacygateway;ask only
missing fields,bothrequired whenbothmissing. Workers bypass stringbase or truthy account;
account env??settings means emptyenv suppresses configured account. Transform fixedWorkersID,
stringbase skips;truthyaccount exactnativepackage addsaccountId,else writes unencodedlegacyURL.
Only hypotheticalbindings/stage projections,no final availabilityclaim.

CF06: Independent verdicts;EVERY diffhunk and seven-file preservationproofs. Preserve11profiles/
11guards/history/193parents43/58/92,M030/65,matrix968/1/969. Fullr01/M0.32/runtime remainopen.
