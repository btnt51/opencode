# Serve CORS — implementation brief v1

Task M0.29.r04.serve-cors-parameters,attempt4/14;failedattempts1/2/3retained; analyst original_plan_contract.
Coordinator owns docs/data only, no production/tests/framework. Baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

- **CORS01:** Only remaining:cli:serve:param:cors,4variants/7inputs/35dimensions.
  Prefix serve --hostname127.0.0.1 --port0, O=http://127.0.0.1:50991; endings
  omitted,--corsO,--cors"",terminal--cors,count0=omitted,count1=valid,count2=Otwice.
  Duplicateargv retainseparatefrozenIDs.
- **CORS02:** Baseline server.mdx23–32 additionalorigins/default[]/repeats;
  commands.ts520–524 string→NonEmptyString→atLeast(0). Effect4.0.0-rc.112
  Param.parseOptionVariadic preservesallvalues/order/duplicates, min0/maxnone;
  withSchema validatespervalue,nottrim/URLnormalization/URLvalidation.
  handlers/serve.ts13 maps[]→undefined,nonemptyforwardedunchanged. Foreground
  cli/server-process.ts58–62,98 doesnotreadserviceconfig; options.cors??config.cors
  no serviceinheritancehere. server/cors.ts defaultallowshttp://127.0.0.1:,
  thereforeOalreadyallowed; adding/repeatingOdoesnotexpand policy. KnotliteralN.
- **CORS03:** Omitted/count0[]→undefined exactacceptedM0.14foreground lifecycle.
  Valid/count1[O] Kforwarding/defaultallow+relatedM0.14CORSHTTP/foregroundN.
  EmptyNonEmptyStringrejection:acceptedCLIjudgment60serve--cors= plusKemptytoken
  equivalence. MissingprimitivevalueerrorK+relatedacceptedCLIchannel. Count2[O,O]
  Kcardinality/predicate+relatedacceptedtwooccurrenceM0.14HTTP,notliteralOcapture.
- **CORS04:** Successstdouttemplate server listening on
  http://127.0.0.1:ALLOCATED_PORT+LF,emptystderr,credentialedhealth200/ownPID,
  oneSIGINT=>ordinary130/signalnull/reap/listener/bootstrapcleanup withinM0.14scope.
  Reuseactualstdioallowed/blockedGET/OPTIONS onlyforCORS; nevertransferJSONstdout/
  EOFexittoforeground. DerivedOGET/api/info200+ACAO=O;OPTIONS204/empty+ACAO=O,
  authorizationallowheader,maxage86400. UnlistedoriginGET200/OPTIONS204withoutACAO,
  notHTTP-denied. Emptyhelpstdout,logicalstderr Missing value for flag --cors.
  Expected: Schema validation failed: Expected a value with a length of at least 1;
  missinghelpstdout,logicalstderr Missing value for flag --cors. Expected: string.
  Both exit1/handlerunreached;notnewOSpreservationobservation.
- **CORS05:** No newruntime required; differencesK, lifecycle/middleware effects
  relatedacceptedN. NeverclaimliteralO/repeated-Owirebytes. ConcreteN-gap=>pause
  dependentacceptance/updateBOTHbriefsbeforecapture. PublicPASS/reviewCLEAR then
  exactone958/11/969;8params29variants+2profiles;M028/65partial. Preservefrozen76/250,
  193parentstatuses,hostname/port/budgets/M4; no protectedfixture reads.

Own specs/rust-m0r1-option-serve-cors-parameter-*,
specs/evidence/rust-m0r1-option-serve-cors-parameters/,
rust/target/qualification/m0r1-option-serve-cors-parameters-r1/ and reviewedexact
matrix/ledger/threecurrentrouting/owncounter. No new capture/test infrastructure.

## Evidence representation clarification v1.1

CORS01–05 unchanged. AcceptedOPTIONSrecords5/7/9 useopaque public body witness:
private_bytes0/private_sha256e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855.
Validate typedlength/digest plusbody_bytes0; preserveoriginalrepresentation,
recordidentity/evidencelink. Do notrequireliteralemptystring,serializewitnessJSON
asHTTPcontent,orclaimrawbodyrecovery. Witnesssupportsexistingemptybodyexpectation.
Attempt1failedfirstdatabuilderassert BEFOREcandidateJSON/projectionwrites;0new
Originalcalls. Preservehistory;attempt2reservedbeforeedits/docsdataonly/0newcalls.

## Metadata clarification v1.2 — analyst root recheck

CORS01–05/v1.1 unchanged. Acceptedinputpaths/digests immutable, includingport
historical-public1.json; CORSattemptnumberonlyversionsNEWCORSoutputs/metadata.
No globalrenaming. TypedOPTIONSemptylength/digestwitnessunchanged,notHTTPbodyJSON.
Failedattempts1/2preserved,bothbeforecandidate/projectionwrites/0newcalls.
Attempt3reservedbeforecorrection;docsdataonly. Verifyinputsidentities/7input35dim
mapping before artifactwrites. No newruntime;publicPASS/reviewCLEARmandatory.

## Typed artifact clarification v1.3

CORS01–05/v1.1/v1.2 preserved. Successfuldecoded_cors remains[]/[O]/[O,O].
Forwarded_cors explicitly {kind:undefined} foromitted/count0, {kind:array,values:[O]}
forvalid/count1, {kind:array,values:[O,O]} forcount2. Rejectedinputsno forwardedvalue.
Remove derivedOPTIONS.body; useexpected_body withkind expected_empty_body,
expected_bytes0,expected_sha256emptydigest,classification
K_expectation_with_related_typed_witness,related_witness_pointers:
/related_stdio_CORS/requests/1/body_witness,
/related_stdio_CORS/requests/3/body_witness,
/related_stdio_CORS/requests/5/body_witness.
Pointersresolveinhash-boundcurrenthistorical-public artifact; historicalwitnesses
unchanged. ThisisderivedKexpectationforO,notobserved/recoveredObytes.
maximum_occurrences:null meansnodeclaredmaximum; missing rejected supplied_value:null
meansabsenttoken,notdownstreamvalue. Failed1/2/3/candidate3preserved;reserve4before
edits, versiononlynewCORSartifacts/metadata, acceptedport1identitiesunchanged.
Validate7/35/types/pointers/hashes/completedwritesbeforepublication;publicPASS+
affectedreviewbeforepromotion;0newOriginalcalls.
