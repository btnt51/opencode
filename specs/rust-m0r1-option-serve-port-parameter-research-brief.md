# Serve port — implementation brief v1

Task M0.29.r04.serve-port-parameters, attempt1/14. Analyst original_plan_contract;
coordinator owns documentation/data/private capture operators, no production/tests.
Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

- **PORT01:** Only remaining:cli:serve:param:port,3frozenvariants/6inputs/30dimensions
  stdout/stderr/exit/selected_value/effects. Prefix serve --hostname127.0.0.1;
  endings omitted; --port 0; --port=0; --port=1; --port=-1; --port=1.5.
- **PORT02:** K: docs packages/web/src/content/docs/server.mdx:23 default4096;
  commands/commands.ts:519 optionalinteger; Effect4.0.0-rc.112 Primitive.integer
  Schema.Int safeinteger, notunsigned/positive. Inline values accepted; -1 parser
  valid,1.5 rejected beforehandler. Handler forwards value; cli/server-process.ts:
  58–62 reads service config onlyinservice mode. Foreground server/process.ts:
  138–155 scans from4096 onlywhenabsent, increments onEADDRINUSE; explicit0/1/-1
  directbind,0preserved. No serviceconfig port precedence intheseinputs.
- **PORT03:** Omitted K scanfrom4096 with nativegap(M0.14 explicitlyopen).
  Separate0 reusesliteralacceptedM0.14 foreground: ephemeral loopbackURL+LF,
  emptystderr,oneSIGINT=>ordinary130/signalnull,reaped,credentialedhealth200/ownPID,
  bootstrapandcleanup. Inline0 Kparser equivalence+relatedN, notnewliteralcapture.
  Explicit1 K integer1/directbind; availability/rights/nativeoutcomeunknown.
  Explicit-1 Kparserallowed/nativebind; nativeerror/streams/exit/cleanupunknown,
  notparserrejection. 1.5 Kparserrejection: servehelpstdout,stderr invalid--port,
  1.5,integer,exit1,handlerunreached; acceptedinvalidport relatedonly, notliteral
  execution or globalruntimepreservation.
- **PORT04:** Only3newnativequestions: omitted(withown4096occupied/4097free,
  verifyactual4097); explicit1(actualsuccess/failurebranch); explicit-1(native
  outcome). Ownedisolatedfixtures/syntheticcredential, bootstrapbefore/after,
  successfulreadiness/ownPID/oneSIGINT/exit/reap/listenerclosure; failedactualstreams,
  exit/noreadiness/noleftlistener. Actualisolationproof, nothelperassumption.
  Bothbriefs needcaptured-outcome update beforepublicacceptance.
- **PORT05:** Immutablepubliccoverage/safeobservations/publicPASS/reviewCLEAR,
  exactlyonepromotion956/13/969=>957/12/969; remaining9params33variants+2profiles;
  M028/65partial. Preservefrozen76/250/history/hostname/M4; noprotectedfixture.

Own specs/rust-m0r1-option-serve-port-parameter-*,
specs/evidence/rust-m0r1-option-serve-port-parameters/,
rust/target/qualification/m0r1-option-serve-port-parameters-r1/,
privateownedcapture; reviewedexactmatrix/ledger/threecurrentrouting/ownbudgetonly.
No newtests/genericinfrastructure. Runtime clarification and captured outcomes
mustremainpaired; unknownnativeoutcomesnotpredetermined.

## Runtime clarification v1.1 — PORT04-R1–R4

R1: Exactly3targets: prefix serve --hostname127.0.0.1 with endings omitted,
--port=1, --port=-1. Supporting CLI/preflight separatelylabelled. Narrowprivate
operator adaptedfromacceptedhostnamecapture, no production/tests/framework writes.
R2: Actual distinct user/mnt/PID/net namespace IDs,onlylo,noexternalroute and
closedpreflightprobes BEFOREtarget; helperaloneprovidesenv/tempnotOSisolation.
Omitted ownlisteningguard127.0.0.1:4096 plus4097freeprobeclosedbeforelaunch;
targetactual4097, guardseparateidentityandseparateclosure.
R3: ONE90sstartupdeadlinefromlaunch coversannouncement/credentialedhealth200;
HTTP<=min(10s,remaining). TargetPID/startidentity/netns/socketownerbound. After
readinessoneSIGINT,10snormalcompletion/reap;fallback2seachonlyifneeded/allrecorded,
notnormalcompletion. Nativefailureactualnaturalexit/error/streams, port1branch
and-1diagnosticunpredetermined. Timeout/malformed/setup failure distinct failures.
R4: Phase-specific socket/readiness/terminal/closure;bootstrapbefore/after,reaping,
ownedroots/portsreleased. Outsideobservernonrunning observedgenerationsonly,
nonexhaustive. Retainallsamplingerrors/unknowncauses; noartificialzeroerrorsgate.
Mandatoryfactsneedsufficientphaseevidence plusindependentterminal/closure; aggregate
failurecannotberewrittenassuccess. BOTHbriefscaptured-outcomeupdate beforepublic
acceptance;capturecompletealone notPASS/promotion.

## Captured-outcome addendum v1.2 — PORT04-R5/R6

R5: Three actualtargets captured. Omitted own4096guard/free4097closedprobe then
AF_INET127.0.0.1:4097/targetPID32/start48999950; exactstdout
server listening on http://127.0.0.1:4097+LF,emptystderr,credentialedhealth200/PID.
OneSIGINT=>ordinary130/signalnull/reaped/nofallback/timeout;~9.195sreadiness,
~0.172sSIGINTtocompletion. Port1stdoutempty,naturalexit1/signalnull/reaped,
noactions/health; logicalnativecause Error: permission denied 127.0.0.1:1,
fixture-specificnotuniversalport1ban. Port-1stdoutempty,naturalexit1/noactions/
health/reaped; logicalnativecause RangeError: The value of "options.port" is out
of range. It must be >= 0 and <= 65535. Received -1. Downstreamnativefailure,
notparserrejection. Stack-bearingstderr769/831bytesprivate; publicsanitized
logicaldiagnosticplusrawhash/length, notliteralcompletestderr.
R6: Eachrawcapture_complete=true/wrapper0/observer0/bootstrapunchanged/helper
cleanup/inner+outerrootsabsent/7of7observednonrunning,nonexhaustive. Omitted7
PermissionErrors afterSIGINT+validemptysample490008.733270811. Port1/-1each4errors
begin~0.04sbeforeparentterminalobservation. Causesunknown; noexit/afterexit
attribution. IndependentTCPtable read afterreap: omittedonlyguard4096;1/-1empty.
Noexacttabletimestamp; useexecutedordering/completionrecords, don'tinventtime.
Guardclosedseparatelythen4096rebindprobeclosed. Provesnoretainedlistenerinthatphase,
notneverlistener. No furthernativegapsifmandatoryanchorsverified; retainsampling
errors. VerifyactualsupportCLIinventory, notassume9. PublicPASS/reviewCLEAR still
mandatory;rawcapturecompletionisnotacceptance.
