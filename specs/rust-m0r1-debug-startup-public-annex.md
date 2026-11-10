# Public startup annex v1.0.1

Supersedesv1.0. TaskM0-R1-CLI-DEBUG-STARTUP/DBGSTART01–06. Sharedpublicrecord/
binding/auditschema followsreferenceannexv1.1 exceptstartupdeltasbelow.

Sourceorder:P02,P03,E01,E02-new,E02-legacy,E02-precedence,E03,V01,V02,V03.
Each→<source>-H then<source>-C, exactly20groups/assertionsS01–S20 ingrouporder.

| Suffix | Operation |
| --- | --- |
| -launch | serve --service |
| -ready-attempt-NN | authenticatedGET /api/info WITHOUTquery/Locationheader |
| -early-http | GET agent |
| -early-cli | debug agents |
| -config-http | GET config |
| -config-cli | debug config |
| -activation-attempt-NN | GET integration |
| -plugins | GET plugin |
| -final-http | GET agent |
| -final-cli | debug agents |

H follows tableorder,C reversesONLYearly-http/early-cli. OtherGETpaths
/api/<endpoint>?location%5Bdirectory%5D=%2Fsandbox%2Fcwd,ownedauth/nobody.
Readinessmax25attempts,10srequest,200msaftervalid503,stopfirstvalid200. BOTHvalid
503/200bodies: version:string,pid:positiveinteger(notboolean),urls:string[],
paths:{tmp:string}. Completebodyretained. Unexpectedstatus/invalidbody/transport
error/timeout/exhaustionpreventscomplete. Integration5attempts/200ms/10srequest.
Everyattemptvisibleorderedrecord; noagentstatepolling or earlyagentretries.
Minimum20servers60CLI120HTTP; everyextraattempt incrementsHTTP/orderedcounts.
Thesearecapturelimits,notstartupguarantees. CLIinternalinfoprobesareordinaryCLI
operation,notorchestratorLocationwarmup; directHTTPcountsdo notdoublecountCLIcalls.

Expectedgroups:id,source_group,phases,config_http,config_cli,final_http,final_cli.
Phasesfour{rank,http,cli}:0empty,1sixdefaults,2sevendefaults,3configured. Freeze
completeHTTPstatus/bodytext/JSON andCLItext/JSON/stderr/exit/signal/formatflag.

ProvenanceSHA ofaccepted specs/rust-m0r1-debug-reference-expected.json.
Selectsourcegroupbyexactid; configured/final=lastmatching/api/agent HTTP and
itsdebugagentsCLI, config=firstconfigHTTP/debugconfigCLI. Default7 source P02
EXCEPT E01/V01 useOWNfinal7 (customconfigroot). Noarbitrarystringreplacement.
Default6 removesONLYid:plan fromcorresponding7; everyotherrecord/orderpreserved.
EmptykeepsgroupHTTPenvelope. Independentlyfreezealltext BEFOREnewcandidate.
Source-derivedpermittedobjectsarenotautomaticallyruntimecoverage.

Schema/contract1.0.1,taskabove,profilestartup,20assertions{id:S01..S20,group,
result:pass|fail}. Agentrecords matching_phase_ranks ascendingALLcompleteobject
matches. Nondecreasingrankassignmentexists; finalreadseffectiverank3 evenwhen
valuesalsomatchrank2. Finalobjects remainexactconfigured.

phase_coverage four{rank,matching_capture_ids,definite_capture_ids,classification}.
matching IDs coverliteralcompatibleobjects; definiteearlyIDs onlysingletonmatches,
plus successfulpostboundaryfinalIDs forrank3. Classification definitely_observed
ifdefiniteIDsnonempty, ambiguous_match_onlyifonlyliteralcompatibleIDsnonempty,
source_derived_onlyifnone. Ambiguousvaluesneverclaimactualphaseuniquelyobserved.
UnobservedtransientphasesareNOTpassed asruntimecoverage.

Bindings OPENCODE_M0R1_DEBUG_DISCOVERY_PROFILE=startup;
OPENCODE_M0R1_DEBUG_STARTUP_INPUTS and OPENCODE_M0R1_DEBUG_STARTUP_INPUTS_SHA256;
OPENCODE_M0R1_DEBUG_STARTUP_EXPECTED and OPENCODE_M0R1_DEBUG_STARTUP_EXPECTED_SHA256.
ExistingdebugPREPARE_OUTPUT/FIXTURE_MANIFEST(+SHA256)/AUDIT_OUTPUT/RAW_OUTPUT and
baseline/identityparameters retainmeanings. PublictestpathsDEBUG_STARTUP_REPORT,
DEBUG_STARTUP_INPUTS,DEBUG_STARTUP_EXPECTED,DEBUG_STARTUP_AUDIT. RawROOTonly.
Producerexternal_audit_pending:true/final_accepted:false; externalacceptanceneeds
capture+checks+independentaudit+tests+review. Native/fullM0notclaimed.

Mechanical record clarification beforewriters: each publicgroup additionally
contains source_group:string and ordering:'H'|'C' fromfrozeninput. ReadinessHTTP
records additionally expose location_headers:[] (actual controlled request's
Location headers, normallyempty); fullAuthorization secretsarenotpublicfields.
Inputlogical readinessID is <group>-ready andintegrationID <group>-activation;
publicattempt IDs add -attempt-NN. Everyattempt hasownorderedHTTPentry. No report
field expectation_sources isrequired; oracleprovenance livesinfrozenexpectedonly.
Other exact fieldnames (identity,inputs,raw_capture,cleanup,preservation,audit)
are the publicreferencev1.1 annex's structures, withstartupversion/task/profile.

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
