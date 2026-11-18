---
status: done
baseline_commit: dfff2e526b90f954116f8068e31d8e7118fe0905
story_key: 1-006
atomic_task: M0.32.r03.native-vertex.adc-renewal
review_loop_iteration: 2
---

# Vertex ADC: renewal after real expiry

VR01–06 in paired briefs v1-final. One retained public auth definition, real STS
responses token1/expires1 and token2/expires3600; wait>=1100ms after initialsettlement,
headers1/2/2 and cumulative requests1/2/2. No SDK mocks/clockpatch/cloud/model.
Fresh isolated child, scope<=10s, child<=30s, overall<=60s; receiverstop/refusal/reap/rootcleanup.
Production/helper writes NONE. Tester owns rust/e2e/tests/vertex-adc-renewal/;
coordinator docs/evidence/outer supervision. First failed gate STOP;14attemptlimit.

## Review Triage Log

Review6: typedmarker failurechannel,awaitstop,boundedTCP cleanup corrections.
Attempt7: actualtimestamp capturedatconstruction rejected; preservedN.
Attempt8: lazyactualmarker+orderingvalidator, currentstrict/native/canonical/publicQA/format PASS.
Affectedreview8 CLEAR/40refs+4fixturehashes; accepted8/14, currentruntime8.
