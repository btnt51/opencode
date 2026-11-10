# Implementation-only source derivation v1.0.1 — debug startup

NOT FOR TESTER. DBGSTART01–06, pinned baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
ROOT verified all16B sourcefiles againstpinnedGitblobs andcurrentbytes, andfour
Chelperblobs. This verifiesidentity, notthe semanticproof below; independent
review mustCLEAR proof beforeoraclefreeze/writers.

| B-relative path | Lines | Git blob |
| --- | --- | --- |
| packages/core/src/agent.ts | 65–90,124–129 | 2130cb95d15b1e9917a23271fc93a405a8ee7671 |
| packages/core/src/state.ts | 172–193 | eafee2696e5645a215c19fdc4db341d283715359 |
| packages/server/src/handlers/agent.ts | 8–14 | 713cf3f62626db1d4fc52999390db97d5551e975 |
| packages/server/src/location.ts | 18–28,57–68 | 83e66df301dd5b3ecec1a391ff546fc54f872313 |
| packages/core/src/plugin/internal.ts | 217–272 | 04e86ab702394f01606cfd72a83fc49b952849c4 |
| packages/core/src/plugin.ts | 125–174 | 8ade6826585f68e05e096720164c835abfdb0100 |
| packages/core/src/plugin/agent.ts | 86–155 | d0d12713ea414be7bdd8702e6fdb89ed377552d9 |
| packages/core/src/plugin/plan.ts | 27–47 | 39f8b54c50029eb85e178e36df27f0abf6b44257 |
| packages/core/src/config/plugin/agent.ts | 45–136 | 7f96a3f22af57cac0a426bec7cf6094efb5baefd |
| packages/core/src/config.ts | 240–276,351–354 | a56c1119f91b028ee41acdb1d61b9ec5c8dd5c50 |
| packages/core/src/plugin/supervisor.ts | 142–172,209–247 | bb5a8e7e5a99c1d566d0e4448ac07b6515d2efa9 |
| packages/core/src/filesystem/watcher.ts | 87–96 | b5c438661d0b167392370e6a7e597dbc78cffbcf |
| packages/cli/src/server-process.ts | 108–139 | cce3a2c53b9969f49ea9b5276342fc436f5571c0 |
| packages/core/src/config/plugin/source.ts | 124–148 | ef1057abe82d7bf9b86037b9392418bfadfcbdc2 |
| packages/core/src/plugin/sdk.ts | 28–42 | a71b2f98c4681fa796d37fd14dcd56749a5597c4 |
| packages/core/src/plugin/instance.ts | 27–33 | d1e5056ddbd8baab11b2f814f7e285e8bde95f15 |

Agentinitiallyempty. Synchronousrebuild publishescompletevalue;HTTPreturnsone
complete snapshot. Three builtinagenttransformwriters found: AgentPlugin then
PlanPlugin then ConfigAgentPlugin, serialactivation. Firstwrites6defaults,
secondaddsplanwithnoexistingrecordchange, thirdappliescompleteconfiguredtransform.
Sixequalssevenminusplan, preservingallotherrecords/order.

Configinitialcomplete loadprecedesexposure. Alltenfrozenfixtures explicitly
filewatchdisabled; theirfiles containno plugin directories or plugins config.
SDK/instance stores initiallyempty. Immutableinputs/emptywatcherstreams prevent
changed discoveryreload. Identicalrescans no-op andunchangedplugingenerations
retainprefix. Do notclaimabsence ofeveryreloadinvocation. Reviewer mustverify
normalization addsnopluginoperation, noexternalregistration, andboundedrun cannot
reach24hour refresh. Rejectextraallowedvariants ifproofincomplete.

C currentlaunch chain (noHTTPwarmup):
- rust/tools/cli-debug/capture.py:44–48 blob dc0c547087fdae99bd0c2abf89baee05d1849498
- rust/tools/cli-auth/capture.py:148–156 blob fd3fafd6ac670fe4587991b5ae4443581db69888
- rust/tools/cli-plugin/capture.py:170–188 blob 16ec88870e6d6bbc1adbe1703b1cdaac84c86ba2
- rust/tools/cli-lifecycle/capture.py:138–150 blob 90a7ef7508a2bd13a1d5f5a818d91d2f9a1c77e6

Registrationpolling readsownedregistration/process evidence; noLocationrequest.
Serverregistration follows onListen; Locationresolution occursinrequestmiddleware.

## Required independent gate

Confirmcompletewriter/order/nochangedreload/transportreadiness proof beforeROOT
freezesfixtures/startsproductionwriters. Unknowns requireBOTHbriefrevisions.
Coordinator flagged actualpriorP07secondaryserver HTTP503 service_starting after
registration observation: confirmwhetherregistration guarantees APIrouterready.
Ifnot, establishowned non-Location transportreadiness with everycontrolreply
retained andcorrectcounts; nohiddenwarmup or expected-agentpolling. No oracle
frozenuntilthisquestionresolved. Source-derived6phase isNOT runtimecoverage.

## v1.0.1 corrections supersede prior global-default/readiness conclusions

Atomic/writer/immutable/no-plugin/nochangedreload evidence above remainsapplicable.
Agent.ts56–61 embeds global.config. E01/V01 acceptedconfigdocs haveusername/
providersonly, NOagents/default_agent/permissions; ownfinal7 thereforedefault7.
Do not substituteP02 records. Exactdiffpointers vsP02:/data/0..6/permissions/8/
resource, plus/data/2/permissions/23/resource (exploreduplicate); values change
/sandbox/config/* to/sandbox/custom-config/*. This corroboratesprovenance; no
stringreplacement. OthersshareP02placementbutretainownHTTPenvelope.

RegistrationALONE insufficient: packages/server/src/process.ts63–81 registers
before router;92–109 publishesappthenready;169–195 dispatchesreadyrequests,
184–187/204–219 providesauthenticatedstartupinfo503. ServerGrouphasnoLocation
middleware (protocolapi155–168); readyhandler usesServerInfoonly (handlersserver6–19).
Thus validinfo200 establishesappreadinesswithouttestedLocationinitialization.
CLIdebugagents13–19 callsensurebeforeagentread; clienteffectservice205–255 probe
usesONLY/api/info, preservingCLI-firstLocationoperation.

Newpinnedsourcepaths/blobs below. Independentreview MUSTverifycorrectedproof
beforefreeze/writers. Previousv1.0 source-gateP1s remainfailedhistory, notaccepted.

- packages/server/src/process.ts:63–81,92–109,169–219 blob 87a8c3912048bcfb6227fc0e8ecb0f3df1686afa
- packages/protocol/src/api.ts:155–168 blob e837cff1165362be72d04cdd14cfee039cb2d20b
- packages/server/src/handlers/server.ts:6–19 blob 15c6992d9163ca51f400d9f7c4d8790528850962
- packages/cli/src/commands/handlers/debug/agents.ts:13–19 blob 784d8648360ded2fb22b0399d66e24f0eaba4d7c
- packages/client/src/effect/service.ts:205–255 blob db2d15e46e634eec2f60841b649e95883fd3569c
