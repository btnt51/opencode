# Implementation brief v1a — M0.32.r03.provider-openai.chatgpt-browser

OB01: Core openai/chatgpt-browser differs from existing native OpenAI. Native default
managed-OAuth source N/A preserves supported explicit/custom caller auth.
OB02: Freeze ten OBK01–10 K facts in public-contract-v1.md, including listener/PKCE/
callback precedence. EXTERNAL supplies bounded begin/cancel only.
OB03: Exact token/expiry/nullish claim precedence, including empty string; no invented
JWT signature verification or runtime token-schema rejection.
OB04: Browser refresh applies. New metadata replaces old when present; absent new
metadata falls back to old. Headless remains separate.
OB05: EXTERNAL8/N7 AUTH_OPENAI; Auth-v15 O01/O05/O02/O04/I07; Console7 OC01/N4,
OC05/N5. Source_composed, literal completion/refresh false. No unknown deterministic
contract/contradiction requires new Original; fixed cloud alone does not require it.
OB06: Preserve14familyIDs/budgets/13other obligations and false whole flags; headless/
model/transport separate. Zero new Original/runtime/tests. Fresh read-only publicQA,
private source review, canonical and formatting required; stop first failed gate.
Coordinator owns specs/rust-m0r3-openai-browser-* docs/evidence and epic tracking.
Production/test write paths NONE. No capture/validator framework.

Pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a sources:
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/plugin/provider/openai.ts
SHA6fd847cad685742859925cb7e564e8bd22c6ddfba14e1803ab70fbe68c7e818d;
browser50–107/listener109–165/exchange323–336/refresh338–353/request355–364/
credential366–375/PKCE377–389/authorize391–405/claims407–419.
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/integration.ts
SHAf89817cd8ecf67cbb3b53ae4b84f979b03c1f8f70f0d56ba55ecd1729fac01f0;
shared settlement/resolve683–700.
Native accepted profiles3 row29; moonshot-openai-config/reference1.json pointers
/profiles/1/auth and /profiles/1/Core.

Analyst precision clarification: expires > now+300000ms (equality refreshes withhook).
Primary listener initial1+retry9=10total, fallback10total; not10additional retries.
