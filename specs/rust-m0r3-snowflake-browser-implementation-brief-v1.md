# Implementation brief v1 — M0.32.r03.provider-snowflake-cortex.browser

SF01: Core snowflake-cortex/browser, no dedicated native Snowflake namespace;
accepted OpenAICompatible catalog snowflake-cortex applies separately from caller auth.
SF02: Exactly12 SFK01–12 K facts preserve account/role, fixed HTTPS issuer, PKCE,
callback and error ordering. SF03: Basic credentials, form exchange, schema, returned
refresh-token fallback, expiry default and account metadata; initial requires refresh.
SF04: Applicable refresh. Truthy selected env token bypasses renewal returning saved
OAuth unchanged; nullish selection distinct from truthiness. Source401/attempt2 retry
is K, not literal request/retry N. Model baseURL does not redirect OAuth.
SF05: EXTERNAL8/N7 AUTH_SNOWFLAKE begin/404/cancel/refusal/cleanup; Authv15
O01/O05/O02/O04/I07; Console7 OC01/N4 and OC05/N5. Source_composed; no literal
Snowflake completion/refresh/env-bypass. No unresolved contradiction needs Original.
SF06: Preserve model/discovery/transport/retry/dependency owners,14ID/budgets/13others
and broader false flags. Zero new Original/runtime/tests. Coordinator docs/evidence
ownership rust-m0r3-snowflake-browser-*; production/tests NONE. Fresh publicQA,
source review, canonical/format. ID-only roster/compatibility views, raw sources hash-only.

Pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a sources:
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/plugin/provider/snowflake-cortex.ts
SHAf13da5a7e55d7c9b4de5adf4404a69518d0b39e29a02af448e359ee400c6d060:
schemas17–34/token50–77/refresh79–80/register83–103/browser104–171/settings175–203/
transport211–244/normalize249–256/issuer258–260/endpoint262–265/environment267–269.
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/integration.ts
SHAf89817cd8ecf67cbb3b53ae4b84f979b03c1f8f70f0d56ba55ecd1729fac01f0 resolve683–700.
Accepted specs/evidence/rust-m0r2-credential-discovery-reconciliation/profiles1.json
SHAeff4b5098b70aad48699f4b60041e5cbdfa34f5097a385c8032e76b75a4e9cd5:
/rows/30/id provider:OpenAICompatible, /rows/30/catalog_default_route_ids/128 snowflake-cortex.
Applicability4 acceptance authority SHA dc750b90d3519d4f731297fc911361596dcbf6ca64a083b33fecfd6c2b1058be.
No new framework, fake SDK, cloud or account prerequisite.
