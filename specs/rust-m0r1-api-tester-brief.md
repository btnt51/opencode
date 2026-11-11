# TESTER BRIEF v1.0.4 — M0.15 finite api reference

PlanFIRST, ownONLY tests/cli-api/test_api.py. No production/helperimplementation/privateartifactinspection. API01–07 mapping: create/data/headers; pathparams/server; query; raw/no-content; HTTPerrors/headeroverride; requestrejections; evidence/cleanup.

PUBLICcompanions source-runtime and M0.11 session-delete testerbriefv1.0.2 operations. MODULEimporttest_mcp_list; compose TestMcpList("test_three_profiles"), registercleanup BEFOREsetUp. Selectfresh root/project WITHOUTmkdir, emptyprofile/bootstrap,_configure_environment(),_install_runtime()ONCE. ROOTinputsP/runtime/completeSOURCEpreflight fromPARENTenv. PersistEACHcompletepreflightBEFOREassert/nextop: stopped+LF then P--version opencode vlocal+LF, exit0/stderrempty. Publicresultskeys process_started/exit/stdout/stderr/timed_out/reaped/signal/elapsed_seconds/completed_monotonic/completed_at_utc. Preserveinheritednamespaces, addapi andprofiles.empty.cwd.

Ownservicepublicarrays sethostname127.0.0.1, setportAVAILABLE_NONZERO, setpasswordmcp-list-test-password,start; holdportthroughsetters/releasebeforestart, service_maybe_startedBEFOREstart. StatusURL U. HTTPBasicusernameEXACTopencode/passwordEXACTmcp-list-test-password. HTTP10s retainsknownstatus/partialbytes/readerrors BEFOREfailure. Verify /api/info and /openapi.json operationIDs session.create/get/list. Earlyhealth503 fullhealth envelope allowedbounded90s, NOTlifecyclecode object.

NineCLIcalls P suppliedprefix:
1 P api session.create --data JSON --header "Content-Type: application/json" --header "X-API-Fixture: owned". JSON={title:"API_OWNED",location:{directory:BOOTSTRAP},metadata:{fixture:"API_DATA"}}. Retain {data:SessionInfo} ID S, independentreadbackfields.
2 P api --server U session.get --param sessionID=S, envOPENCODE_PASSWORD=mcp-list-test-password. Sameenvelope.
3 P api session.list --param directory=BOOTSTRAP --param parentID=null --param order=desc --param limit=1. ExactlyS in {data:[...],cursor:{...}}.
4 P api DELETE /api/session/S. Genuine204, ZEROstdoutbytes.
5 P api GET /api/session/S. 404JSONerrorbody.
6 P api GET /api/info --header "Authorization: Basic WRONG_TOKEN"; tokenencodesopencode:wrong-owned-password. 401EMPTYresponse.
7 P api fixture.operation.missing.
8 P api session.get (missingrequiredparam).
9 P api GET /api/info --header BrokenHeader.

Fixture: HTTPPOST/api/session createsOLDemptyinside/titleAPI_OLD BEFOREcall1; then S; then ownedOUTSIDEdir/HTTPPOSTemptytitleAPI_OUTSIDE/newerthanS. VerifyOLDolderS/OUTSIDEnewerS via returnedorderingmetadata/publiclists, NOTsleeps. Call3 detectsdroppeddirectory (OUTSIDE) orlimit (2inside). PublicGET /api/experimental/session/ID/export=>{data:{info,messages}} retainscanonicalOLD/OUTSIDEexports; bothunchangedafterdeletion/errors. Aftercall4, Sdetail/export404, inventoryexactOLD+OUTSIDE, noextraIDs. POST uses location:{directory:DIR}; explicitcreateddirsOWNED (notbootstrapbeforeinstaller). NoSessionprompts/models.

ResponseTEXTpassedthrough/wrappersretained; NOformatflag. EmptybodyZEROstdout; non2xxbodyonstdout, stderr HTTP STATUS STATUS_TEXT+LF/exit1. Exactoracles/frameworklogicaldiagnostics awaitROOTcapture BEFOREwritingGO. Expectedmessages: operationnotfound, missingsessionIDpathparam, invalidheadername:value. FullstderrPRIVATE/hashbound, no codeframes/Authheadervalues published.

active GET/api/session/active {data:{}}, stableinfo version/PID/URLs, bootstrapopencode.jsonBYTESunchanged (servicepasswordsetupallowed). CLI30s/service90s/poststop10s/fallback2seach; completeoriginalJSON/requests/streams/configprivate/hashbound androotprojections. One stdlibunittest/ninecalls fromC/rust/e2e, PYTHONPATHcli-mcp:cli-api. ROOTexecutesapps/tests/audits/review; testerASTonly. SixparamresidualsM0.29, whole/nativeopen.

## v1.0.2 — captured public oracles; final test writing authorized

Initialcapture NOTacceptance; ninecasesunchanged. CREATE/GET/LISTexit0, JSONwrapper+ONEtrailingLF, stderrempty. DELETE204exit0/ZEROstdout/stderr. NOTFOUNDexit1/stdoutJSON+LF EXACT {_tag:"SessionNotFoundError",sessionID:S,message:"Session not found: "+S}, stderr EXACT HTTP 404 Not Found+LF. UNAUTHORIZEDexit1/ZEROstdout/stderr EXACT HTTP 401 Unauthorized+LF. Last3exit1/ZEROstdout; frameworkstderr PRIVATE/hashbound.

AfterANSIremoval assert ONLYlogicalSUBSTRINGS: UNKNOWN `Operation not found: fixture.operation.missing`; MISSING_PARAM `Missing path parameter: sessionID`; BROKENHEADER `Error: Invalid header, expected name:value: BrokenHeader`. No undocumentedprefix/fulltracerequirement.

CREATE/GETJSONstructurallyidentical/matchdeclaredfields, propertyorderNOTimposed. LISTdata EXACT[S], cursor.previous/cursor.next opaqueSTRINGS, doNOTdecode/private-stateinspect. HTTPwrappersretained/oneLF. Deleteddetail/export404. Publicordering OUTSIDE>S>OLD, inside[S,OLD], postdelete[OUTSIDE,OLD]. Bothsentinelcanonicalexportsunchangedthrougherrors, activeempty/identity/bootstrapbytespreserved. Existingbounds/cleanup/privacy/reviewstrict.

## v1.0.3 — exact public composition and existing response/evidence requirements

Use EXACTpublicsequence (no bootstrapmkdir/directTestCaseimport):
```python
import test_mcp_list
inner = test_mcp_list.TestMcpList("test_three_profiles")
self.addCleanup(lambda: self.assertTrue(inner.doCleanups()))
inner.setUp()
inner.profile_roots = {"empty": inner.root / "project"}
inner.bootstrap = inner.profile_roots["empty"]
inner._configure_environment()
inner._install_runtime()
```
Preserveinheritednamespaces/profiles.empty.cwd. Holdnonzeroreservedport THROUGHsetters,releaseimmediatelyBEFOREstart; markservicepossiblebeforehand. PersistEVERYcompletedpreflight/CLI/serviceresult BEFOREassert/nextop. Requireactualstarted/reaped/notimedout/expectedexit/nosignal/completionwithinassignedbound; laterexpectedexitcannoterasetimeout. Retainfallback/unreaped/partialfacts.

ReadinessONE90swindow, retryvalid503FULLhealth (version/ownpositivePID/URLmembership/paths.tmp,extrasallowed). HTTP10s ANDremainingstartupbudget. Preserveknownstatus/availablebytes INCLUDING IncompleteRead.partial/timing/readfailure BEFOREpropagation; no partialcomplete. Alloriginalsprivate/hashbound, noAuthvalues/frameworktracespublic.

ActualOpenAPIfields: paths["/api/session"]["post"].operationId=session.create; paths["/api/session"]["get"].operationId=session.list; paths["/api/session/{sessionID}"]["get"].operationId=session.get (notarbitrarytextsearch). CREATE/GET COMPLETEparsedJSONenvelopes structurallyequal andequalindependentHTTPGET/api/session/S. RequirePRESENTcorrect data.id/title/location.directory/metadata; directoryBOOTSTRAP, metadata{fixture:API_DATA}. Exportdata.info confirmsfields/data.messages==[]. LISTcomplete data==[CREATE.data], cursorsopaquestrings.

EveryJSONstdout INCLUDING404 exactlyONEtrailingLF. Last3errorlogicalsubstringsafterANSIremoval; rawstderrprivate. SnapshotBOTHsentinelexports immediatelyafterDELETE ANDafterallerrors; unchanged/exactinventory/activeempty/bootstrapbytes/stableversionPIDURLs. NineCALLlabels CREATE,GET,LIST,DELETE,NOTFOUND,UNAUTHORIZED,UNKNOWN,MISSING_PARAM,BROKENHEADER implementSEVEN existingAPI01–07 requirementIDs. No newcase/framework/production/helperchange; sixresidualsandalloriginaloracles/deadlines unchanged.

## v1.0.4 — public managed health schema

AuthenticatedGET U/api/info with Basic opencode:mcp-list-test-password. BOTH200 and retryable503 FLATbody {"version":"local","pid":123,"urls":["U"],"paths":{"tmp":"STRING"}}. PIDpositiveINT (managedSERVER, notunittest/servicestartCLI); urlsstringlistCONTAINSU; paths.tmpSTRING; extrasallowed. NOdatawrapper/lifecyclecode requirement. RetainPID/checkstability/coordinatorOSownership. FirstVALID200ready; valid503retry within90soverall, optional200ms; eachHTTP10s/remainingbudget. Unexpectedstatus/malformedtypes/transportfailure/exhaustion FAILsetupwithrecordedevidence. Ninecases/scopeunchanged.
