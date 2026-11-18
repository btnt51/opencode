# Public tester brief v1-final — M0.32.r03.native-vertex.adc-renewal

Return PLAN FIRST, then implement within settled contract. Own ONLY
rust/e2e/tests/vertex-adc-renewal/, including import-only local links. You are not
alone; never revert others. Use documented public APIs/helpers, no production/other
fixture source/search/introspection/debugging/global patching. Coordinator runs gates.

One case ADC_RENEWAL:
VR01/02: Retain one GoogleVertex model/auth definition across3applies.
VR03: Initial STS token1/lifetime1s; real wait>=1100ms after apply settlement, then
same auth obtains token2/lifetime3600s.
VR04: Immediate third apply token2 without request. Cumulative counts1/2/2.
Returned headers initial {authorization:"Bearer ADC_RENEW_1","x-adc-keep":"KEEP"};
renewed/cached {authorization:"Bearer ADC_RENEW_2","x-adc-keep":"KEEP"}.
VR05: Real SDK/files/receiver; scope<=10s, child<=30s, overall<=60s; real stop/refusal,
reap/root removal. No model/cloud/SDK replacement/clock patch. Do not send /probe.
VR06: Strict, explicit Python AST/Bun parse, current readiness, isolated operation,
canonical/format/final review. First failed required gate STOP, preserve partials.
Coordinator reserves before gates. Exact public operations in same-prefix
public-operation-v1.md. Generic helper API document supplied there is permitted;
do not inspect its implementation. No new generic probe framework.

ADC7 initial-only evidence does not establish renewal; this case does not establish
every child facade, renewal failure recovery, platform support/private SDK identity.
Manually assess free-text limits; scripts may check exact structured values/hashes.
Preserve14familyIDs/budgets and whole-r03/M0.32/Epic false flags.
