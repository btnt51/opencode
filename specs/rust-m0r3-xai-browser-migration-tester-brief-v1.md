# Public tester brief v1 — M0.32.r03.provider-xai.browser-credential-migration

Return test PLAN FIRST before writing. Own ONLY rust/e2e/tests/xai-browser-migration/.
Import/call documented public APIs/helpers; never read/search production or otherfixture
source, introspect implementation, patch globals, or inspect raw DB. You are not alone,
do not revert/edit other files. Fresh public context only.
One real case XAI_MIGRATION_PERSIST:
XM01/02: Create5synthetic public credentials BEFORE Location activation. Actual XAI
activation migrates2legacy XAI OAuth/browser records todevice, no login/cloud/model.
XM03: Only those2 value.methodID fields change. Deep equality allother fields/3controls,
IDs/labels/tokens/expiry/metadata/keyconfiguration/order retained; keyactive.
XM04: Fully closegraphA, fresh independentgraphB same FILEDB globalCredential only,
noLocation; exactvalues/order survive,5IDs only.
XM05:2actualdisposals<=10s each, child/native<=60s, overall90beforeunshare/final15reserve;
normalexit/reap/rootcleanup. No OAuth connect/resolve/browser/networkreceiver.
XM06: Strict typecheck/parse/helperhash/currentreadiness, isolatedexecution, publicvalidation,
canonical/format/review. Firstfailedrequiredgate STOP preserve partialoutputs/cleanup errors.
Coordinator reserves before gates. Record real observations, never manufacturemarkers.
Public operations/inputs/results/helpers are fully specified in public-contract-v1.md
and public-supplement-v1a.md at same absolute prefix under /home/btnt51/ai/opencode/specs/.
No reading olderfixtures/source to fill gaps; ask coordinator for analyst clarification.
Manual semantic free-text scope assessment, no substring assertions; exactstructured
values/IDs/hashes/origins remain exact. Only this migrationleaf, broadflagsfalse.
