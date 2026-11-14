# Serve port — public tester brief v1

Task M0.29.r04.serve-port-parameters,attempt1/14. Publicreference artifact validation,
no implementation/testcode. Planfirst; designatedpublicsnapshots only.

- **PORT01:** Oneportrecord,3variants/6inputs/30dimensions stdout/stderr/exit/value/
  effects. Prefix serve --hostname127.0.0.1; endings omitted; --port 0; --port=0;
  --port=1; --port=-1; --port=1.5. Keep absentdifferentfromexplicit0.
- **PORT02:** Integer0/1/-1 acceptedasvalues;1.5 parserrejection beforecommand.
  Foregroundabsence scansfrom4096/incrementswhenoccupied; serviceconfig portdoes
  notdeterminechoice. Explicitportdirectbind;0ephemeral; inline/separate0equivalent.
  -1notparserrejection; port1actualsuccess/failuredependsontheobservedenvironment.
- **PORT03:** Omittedstillrequiresnative4096ownoccupied/4097free=>4097 plusreadiness,
  exit/cleanup. Separate0 acceptedliteral: server listening on
  http://127.0.0.1:ALLOCATED_PORT+LF,emptystderr,oneSIGINTaftercredentialedhealth200/
  ownPID=>exit130/signalnull,reaped,bootstrapunchanged,listenerclosed. Inline0 uses
  K-equivalence+relatedN, notnewliteralexecution. Explicit1chosen1, explicit-1chosen-1
  nativeoutcomes/streams/exit/effectsunresolved. 1.5K:servehelpstdout,stderrdenotes
  invalid--port/value1.5/integerrequirement,exit1;commandnotstarted. NotruntimePASS.
- **PORT04:** Onlyomitted/1/-1 neednewobservations. SuccessneedsannouncedURL,
  credentialedhealth200/ownPID thenoneSIGINT/actualexit/reap/closure. Failureneeds
  actualstreams/exit,noreadiness/noleftlistener. Capturedbootstrapbefore/after and
  ownedcleanup. Await BOTHupdatedbriefs withspecificnativeoutcomes beforevalidation;
  no choosingconvenientbranchafterwards.
- **PORT05:** Validatefrozenargv/applicability/hashes/all30dimensions/K-vs-N.
  No promotionbefore3gapsresolved. Thenexactone957/12/969,remaining9params33variants
  +2profiles,M028/65partial; no wholecommand/profile/Rust/parentacceptance.

Onlysuppliedsource-freepublicJSON/Markdown, acceptedacts/sanitizedobservations.
No production/source/introspection/privatecapture reads, appcalls/tests/edits.
Opaqueprivatepath/hashrefsidentityonly,nofollow; no strictOSsourceisolationclaim.
New testpaths/dependencies/commandsnotrequired. Runtimeclarification and future
captured-outcomeupdate arepaired supplements, notpermissionfortestertoexecute.

## Runtime clarification v1.1 — PORT04-R1–R4

R1: Exactly3newtargets withprefixserve --hostname127.0.0.1,endings omitted,
--port=1,--port=-1. SupportingCLI/preflightseparate. Publicevidenceonly,norunrequests.
R2: Requireactualdifferentuser/mount/PID/networknamespaceIDs,loopback-only,
noexternalroute,closedpreflightprobesbeforetarget. Env/tempisolationnotproof.
Omittedguardown4096listening,4097freeprobeclosedbeforetarget; actualtarget4097,
guardclosedseparately.
R3: Sharedstartup90sforannouncement+credentialedhealth200;HTTPmin10s/remaining.
Socketowner targetPID/startidentity/netns. Success=>oneSIGINT,normalcompletion/
reap<=10s,fallback2seachonlyifneeded,allrecorded/notnormalcompletion. Nativefailure
actualnaturalexit/error/streams;port1branch/-1diagnosticnotyetfixed. Capturetimeout,
malformedresponse/setupfailure notestablishedtargetoutcome.
R4: Sufficientphasebinding/readiness/terminal/socketclosure/reap/bootstrap/owned
roots/ports proofs;outsideobservernonrunning observedgenerationsnonexhaustive.
Preserveallsamplingerrorswithunknowncausewhereunknown,neverattributeautomatically
toprocessexit. Errorsdon'treplacedirectfacts;aggregatefailurecannotbecomesuccess.
Independentterminal/closuremandatory. AwaitBOTHbriefsupdatedwith3actualoutcomes
beforevalidation;capturecompletionorpartialproofnotpromotion.

## Captured-outcome addendum v1.2 — PORT04-R5/R6

R5: Omittedown4096guard/4097freeclosedprobe,target127.0.0.1:4097/PID32,stdout
server listening on http://127.0.0.1:4097+LF,emptystderr,credentialedhealth200/
matchingPID. OneSIGINT=>ordinary130/signalnull/reaped/nofallback/timeout;
90sstartup/10sshutdownboundsmet. Port1stdoutempty,logicalnativeError: permission
denied 127.0.0.1:1,naturalexit1/signalnull/reaped/noactions/health;environment-specific.
Port-1stdoutempty,logicalnativeRangeError: The value of "options.port" is out of
range. It must be >= 0 and <= 65535. Received -1; naturalexit1/signalnull/reaped/
noactions/health. Thisisnotparserrejection. Fullstack-bearingstderrprivate:
769/831bytes+hash publicidentity;diagnosticlinesnotliteralcompletebody.
R6: All3rawcapture_complete=true/wrapper0/observer0,bootstrapunchanged,owninner+
outerrootsabsent,each7of7observedgenerationsnonrunning(nonexhaustive). Retain7
omittedPermissionErrors afterSIGINT+validemptysample;1/-1each4errors beginning
BEFOREparentterminalobservation,unknowncause,noallafterexitclaim. Independent
TCPtable checkedafterreap: omittedonlyguard4096,1/-1empty. Noexacttabletimestamp;
phasefromrecordedordering/completionrecords,notinventedtime. Guardclosedseparately,
then4096rebindprobeclosed. Noretainedlistenerincheckedphase,notneverlistener.
Validate6inputs/30dimensionsincludingacceptedport0/Kfloaterror;supportCLIinventory
separatefrom3targets,donotassume9. No newrunifmandatoryanchorsprovefacts;public
PASS/reviewCLEARbeforepromotion. No newruntime/tester/privateaccessauthorization.
