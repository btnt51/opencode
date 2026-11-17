# Implementation brief v1 — M0.32.r03.provider-openai.chatgpt-headless

OH01: Core openai/chatgpt-headless, label ChatGPT Pro/Plus (headless), separate browser
method; native OpenAI exists, default managed-OAuth N/A is separate caller-auth contract.
OH02: Freeze10OHK01–10. Polling403/404 means pending; other non-success terminal.
Do not invent authorization_pending/slow_down JSON handling.
OH03: Poll success supplies authorization_code/code_verifier for separate exchange;
fixed redirect, headless methodID, expiry and claim precedence. TS response types
are not runtime schema validation.
OH04: Refresh preserves headless method; new metadata replaces old or old retained
if new absent. Shared attempt expiry differs from method-local polling/network timeout.
OH05: Source_composed with Authv15 O01/O02/O03/O04/O05/I07; Console7 OC01/N4,
OC05/N5. No literal OpenAI headless init/poll/exchange/refresh. Browser EXTERNAL N
must not be promoted to headless N. No contradiction requires new Original.
OH06: Preserve14IDs/13other obligations/budgets, browser/model/transport separate;
zero Original/runtime/tests, broader flags false. Fresh publicQA/source review,
canonical/format. Coordinator docs/evidence ownership; production/tests writes NONE.

Pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a:
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/plugin/provider/openai.ts
SHA6fd847cad685742859925cb7e564e8bd22c6ddfba14e1803ab70fbe68c7e818d:
headless170–228/exchange323–336/refresh338–353/request355–364/credential366–375/claims407–419.
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/integration.ts
SHAf89817cd8ecf67cbb3b53ae4b84f979b03c1f8f70f0d56ba55ecd1729fac01f0:
default230/expiry495–515,566/resolve683–700.
Native accepted reference moonshot-openai-config/reference1.json /profiles/1/auth,/Core;
profiles3 rows29 inventory_id provider:OpenAI.

Operational v1a: accepted Auth archive SHAde37fd8f03df415d6436c917dbe3def2c50de6e5f382c41e0e502d4c24ef4ec3,
member m0r1-auth-runtime-v15-r4.report.json SHAa61f52ea6270068dffd085060838cbccef87e511b27aab96ceaf55d3ad0cdf37.
Sanitize selected /cases/58–62,81 to IDs/scopes/CLI exit metadata only. Do NOT copy
complete rows, fixture snapshots/rawstreams. Reviewer checks provenance; QA hashes
archive only. No framework/new capture. See public contract precise schema.
