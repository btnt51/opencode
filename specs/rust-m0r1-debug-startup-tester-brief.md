# Public tester brief v1.0.1 — M0-R1-CLI-DEBUG-STARTUP

Supersedesv1.0. Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Returntestplanfirst. Publicannexv1.0.1 givesexactcatalog/schema/fixtures.

- DBGSTART01: Exactly20H/Cgroups; verifyunchangedliteralinputfiles/modes/env,
  independentfrozenexpectedobjects/SHA. Eachgroup suppliesOWNcompletephaseobjects.
- DBGSTART02: CompareearlyHTTP/CLI toEVERYcompletephase; matching_phase_ranks
  allandonlymatches. PreserveHTTPorder/CLItextformat. Existnondecreasingphase
  assignment; finalreadseffectiverank3 andexactconfiguredobject. Empty→configured
  valid; configured→emptyinvalid. Equal7/configured ambiguousbeforeboundary.
- DBGSTART03: launch→visibleGET/api/info readinessattempts(noLocationquery/header)
  →earlyobservations→configHTTP→configCLI→integration→plugins→finalagentHTTP→
  finalagentsCLI. H earlyHTTPbeforeCLI; C reversesonlythese. Stopreadinessfirst
  valid200,retainprecedingvalid503; earlyagentreadsneverretry. Min20servers60CLI
  120HTTP plusEVERYreadiness/integrationretry. OrdinaryCLIinfoprobesallowed.
- DBGSTART04: ConfigexactfrozenHTTP/CLI. Integration/plugin200 beforefinalreads;
  activeopencode.agent,opencode.config.agent,opencode.config.reference,
  opencode.config.compatibility,opencode.config.worktree,nofailedstates. Final
  exactconfiguredHTTP/CLI. CLIexit0/nullsignal/emptystderr,complete2spaceJSON+LF,
  notimeout/truncation. Do notinventphasevaluesfromcandidate.
- DBGSTART05: schema/contract1.0.1/taskabove/profilestartup; exactly20assertions.
  Recomputeactualmatches independently ofproducerflags. Readinessexhaustion,
  unexpected/malformedresponse/transportfailure/missingcapture/timeout/unknown
  identity/failedcleanuppreventscomplete; mismatchpreventsfunctionalpass. Coverage
  distinguishesdefinite/ambiguous/source-derived-only; finalpostboundary3definite.
  Capturelimitsarenotdurationguarantees; no requirementtoobserveeverytransientphase.
- DBGSTART06: Independentauditbindsreport/fixtures, positiveownedcounts/zero
  remaining,requiredmappingsmatched/protectedunchanged. Producerexternal_audit_pending
  true/final_acceptedfalse; flagsalonecannotacceptitself.

PublicCLI serve --service/debug agents/debug config. AuthenticatedHTTPpathsand
readinessbodyschema inpublicannex. FourABSpaths ROOTsupplies:
DEBUG_STARTUP_REPORT,DEBUG_STARTUP_INPUTS,DEBUG_STARTUP_EXPECTED,DEBUG_STARTUP_AUDIT.
ReadONLYpublicbrief/annex/fixtures/report/audit/ownedtests; NEVERraw_capture.path,
production/diffs/introspection. FirstLocationconsumerCisrequestedCLIoperation;
ordinaryinternalCLI/api/info connectionprobesareallowed.

OwnONLY C/rust/e2e/tests/cli-debug-startup/**, freshcontext;
C=/home/btnt51/ai/opencode/rust/target/continuation-worktree. Pythonstdlibonly.
ROOTfromC/rust/e2e executes python3 -m unittest discover -s tests/cli-debug-startup
-p 'test_*.py'. ROOTaloneexecutesallapps/tests/builds/Git. Preserveotherswork.
Nativeparity/fullM0open. Compareobservablecaseevidencebeforeaggregateflags so
producerfunctionalfalsecannotmaskcase-specificdiagnostics.

Publicrecord clarification: source_group/ordering ineachgroup; readinessHTTP
location_headers:[] recordsactualcontrolledLocationheaders. Logicalready/
activation IDs gain -attempt-NN perreply. Oracleprovenance fixture-only.

Mechanical v1.0.1 public shape clarification: matching_phase_ranks:number[] is
stored on EACH agent record in group.cli[] and group.http[] (only debug agents
and /api/agent captures), ascending all matching phase ranks. It is NOT a group
endpoint-keyed map. phase_coverage is the four-entry group array in rank0..3 order;
matching_capture_ids/definite_capture_ids contain capture IDs in execution order.
Final records retain ALL literal matches; ordering/definiteness treats successful
post-boundary final records as rank3. Integration success requires status200 and
complete retained body/text/JSON consistency, NOT a frozen inventory or exact
integration body. Plugin response additionally satisfies the five active IDs/no
failedstate. Repeated integration attempts are retained under existing bounds.

Public plugin-response shape: body_json is an object with data:array. Each data
entry has id:string and state:{status:string,...}; required five IDs must have
state.status==='active', and no entry may have state.status==='failed'. Other
fields/membership/order are retained without exact-inventory equality. Captured
body_json must parse from the complete body_text; location metadata is retained.

Public C1–C3 (no requirement change): every readiness/integration predicate,
including activation-before-final, selects TERMINAL successful attempt and order.
Consecutive attempt records collapse ONLY for logical-order comparison; retain
all physical replies and validate each stage-specific body/status. Two focused
conformance vectors must exercise ALL runtime boundary predicates; helper-subset
success alone is insufficient. Synthetic vectors never satisfy real report/audit
hash bindings or count as runtime/phase evidence. ConfigCLI equality compares ALL
frozen5 wirefields; actual derived formatmetadata is independently required and
computed, not required as an extra frozenfixturekey. Oraclebytes stay immutable.
