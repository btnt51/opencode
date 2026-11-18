# Implementation brief v1 — M0.32.r03.provider-xai.browser-credential-migration

XM01: Named new N required: generic persistence does not observe real XAI activation
rewriting legacy credentials. One owned activation/migration/fresh-graph persisted
readback, no account/cloud/token exchange.
XM02: Global public Credential seeds before ANY Location request; then real Location
plugin activation via Plugin.awaitActivation migrates2XAI OAuth/browser→device only.
XM03: Device/key/other-integration controls exact. Preserve all other public fields,
generated IDs, labels, tokens, expiry, nestedmetadata, configuration, XAI order; keyactive.
XM04: Close graphA completely; independent freshgraphB same owned FILE DB, global
Credential readback only, no Location. Exact postmigration values survive.
XM05:2realdisposals each<=10s; child/native<=60s, overall<=90s before isolation, final15s
reserve. No OAuth connect/resolve/model/browser/HTTP receiver/usercredentials.
XM06: Strict fixture typecheck/own Python+Bun parse/helper provenance/current readiness,
one isolated observation/public validation/canonical/format/review. Firstfailedgate
endsattempt. Preserve14ID/budgets/deviceleaf and broadfalseflags.
Tester owns ONLY rust/e2e/tests/xai-browser-migration/ including local dependencylinks.
Coordinator docs/evidence rust-m0r3-xai-browser-migration-* and bounded outer orchestration.
Production/accepted-helper writes NONE. No generic framework. LOCAL run_case/proof/cleanup,
EXTERNAL watch_lifecycle/validate_markers, Console dispatch_parent_receipt reused.
Console case-validator OC01–06 MUST NOT run for migration; own small boundary check
uses actual parent chronology, no timestamp rewriting. Publiccontract v1 +v1a precise.

Pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a private sources:
packages/core/src/plugin/provider/xai.ts SHA bf339489b1779abfb2671343f17317d78b5b43f04e52b2b0130e71146faf994d migration77–94.
packages/core/src/credential.ts SHA86f79858c1d7642da62eab521ee5e102316603e23cfa12e693c8be39e4472537 publicCRUD.
packages/server/src/routes.ts SHA9d874bdcf7d3a234740eab520ac306fc364e30dc90ffd234b60c4e81bf5f0108 applicationdb/globalCredential.
packages/core/src/database/database.ts SHAe6497d316724d466e9450c7fc1ced25dd1270ebe24d0745ee72206c04894aeb3 scopedfileDB.
packages/schema/src/credential.ts SHA18afc88d8e8174c663fd4bfa5432232e04ee526435ebe844eefdc23006f73341 shapes.
All paths relative /home/btnt51/ai/opencode/rust/target/v2-baseline/.
