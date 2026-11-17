# Implementation brief v1 — M0.32.r03.provider-poe.browser

PO01: Core poe/browser, no dedicated Poe native43namespace; generic OpenAICompatible
catalog route poe exists. Dedicated absence is not universal native incompatibility.
PO02: Exactly10 POK01–10 K: PKCE/state/optional issuer, ephemeral callback, sanitization,
form exchange/schema. PO03: Key trimmed before nonempty/no-whitespace check; nullable
lifetime, maximum/safeinteger expiry. OAuth credential with empty refresh string.
PO04: Hook EXISTS as expiry_guard, no serverrenewal. Future expiry returns samevalue;
expiry<=now fails, including0. Core5minthreshold may invokeguard yet futurevalue
succeeds unchanged. Failure retains storedvalue/connection, no removal inferred.
PO05: EXTERNAL8/N7 AUTH_POE literalbegin/404/cancel/refusal/cleanup; Authv15
O01/O05/O02/O04/I07 generic mechanisms; Console7 OC05/N5 failed-refresh retention.
Source_composed, no literal Poe completion/expiry. No unresolvedcontradiction requires
Original; fixedcloudendpoint alone doesn't require account/run.
PO06: Zero newOriginal/runtime/tests; preserve14ID/budgets/13others/broaderfalseflags.
Coordinator docs/evidence ownership rust-m0r3-poe-browser-*; production/tests NONE.
Fresh publicQA/source review/canonical/format; rawroster hashonly, ID-onlyprojection.
No fakeSDK/cloud/framework/expiryremoval claim.

Pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a sources:
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/plugin/provider/poe.ts
SHA54773ca765882ee5eada84215a87ca71c94fb29ad32e27f7856b26e94521a40d:
schema14–17/guard33–40/authorize42–112/callback118–127/exchange129–163.
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core/src/integration.ts
SHAf89817cd8ecf67cbb3b53ae4b84f979b03c1f8f70f0d56ba55ecd1729fac01f0 resolve683–700.
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server/node_modules/effect/src/Schema.ts
SHA9358710e2c0d613371d8feeeccb3716fe98a43f67e6aa1076b00d4079a258784 Trim13345–13372.
Accepted specs/evidence/rust-m0r2-credential-discovery-reconciliation/profiles1.json
SHAeff4b5098b70aad48699f4b60041e5cbdfa34f5097a385c8032e76b75a4e9cd5:
/rows/30/id provider:OpenAICompatible, namespace OpenAICompatible, declared_id
openai-compatible, /rows/30/catalog_default_route_ids/111 poe. Acceptedqual SHA
dc750b90d3519d4f731297fc911361596dcbf6ca64a083b33fecfd6c2b1058be.
These are source/catalog applicability K, not native Poe execution. Publicprojection
may contain only minimal identity/route fields; rawauthority hashonly forQA.
