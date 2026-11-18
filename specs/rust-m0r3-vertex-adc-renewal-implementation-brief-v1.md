# Implementation brief v1-final — M0.32.r03.native-vertex.adc-renewal

Analyst-settled VR01–VR06. Production/accepted-helper writes NONE. Tester owns
rust/e2e/tests/vertex-adc-renewal/. Coordinator owns matching specs/evidence/docs.

VR01: ADC accepted7/runtime6 covers initial acquisition/errors, not renewal. No
renewal budget/alias/deliverable or exact-path all-ref git history found. Reserve
distinct budget before gates; preserve ADC7/all other budgets.
VR02: One GoogleVertex model/auth definition retained across three applies. Source
retains a GoogleAuth client promise. Observe public-definition identity only. Root N
composes shared-helper applicability to VertexChat/Messages/Responses, not literal
four-facade runtime coverage.
VR03: First STS token expires1s; real wait>=1100ms AFTER initial apply settlement;
second apply obtains replacement. SDK expiry is established before settlement.
VR04: Replacement expires3600s; immediate third apply reuses it. Successful token
sequence1/2/2 and cumulative STS counts1/2/2 exactly.
VR05: Real google-auth-library10.5.0, owned external-account files/STS, one fresh
child; no clock/SDK mocks/user credentials/cloud/model calls. Scope<=10s,
child<=30s/overall<=60s; receiver stop/refusal, process reap/root removal.
VR06: Strict, explicit parsing/current readiness, isolated observation, canonical,
format/review. No extra failure/recovery case: ADC7 initial failures plus unchanged
translation K are bounded reuse, not renewal-failure N. Preserve14IDs/budgets and
whole-r03/M0.32/Epic false flags.

Pinned Original3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a under
/home/btnt51/ai/opencode/rust/target/v2-baseline/:
packages/ai/src/providers/google-vertex-shared.ts
45271b9fb0f73c34d552a7d98b0aabef8d4fd57fd4058499f78f6e4a2608ba1f;
packages/ai/src/providers/google-vertex.ts
c537b34106d8d7498bbd3ccf18fa66a689ca2668586e03915befd8ebd2a5c533.
SDK node_modules/.bun/google-auth-library@10.5.0+759ce506b1ed1a42/node_modules/google-auth-library/build/src/auth/:
baseexternalclient.js c8d2b1c21079e1d8129181a6a6109ddbc6b68188a0f0947a8f3485274bf415e4;
authclient.js 2cb3aad4b2985d7b7fb0123f36e9d3b837857be4e4638f61f5cdf37624ca8a9e;
googleauth.js 206721dbc822433cf069bba86aa3b60702f4ca9d74b628666d7eab3dba1a3016;
identitypoolclient.js 4a0f123357c45e1b5186afc432b7f2128ffe49cebefca9434b00f9d502d282b0;
stscredentials.js 360cbeac6f0de23865983b1a8f144ccd9f09e17f331f222b27a1025aa9a53e48;
oauth2common.js a7c5b7dde3cb6274fa507aeed4aebe7c4ad6ec350e183f26acd03d24625076e8.
Explicit project enters GoogleAuth and cached lookup precedes discovery. Default
eager threshold300000ms; pending refresh shared. Successful STS200 here exactly2.
