# TESTER BRIEF v1.0.3 — M0.08: session list reference

Planfirst. Own only tests/cli-session/test_session_list.py. No production/helperimplementation/privateDB inspection. Public CLI/HTTP +declared frozenhelpers only.

Follow specs/rust-m0r1-source-runtime.md. Import module test_mcp_list; compose TestMcpList("test_three_profiles"). Immediatelyregisteroutercleanupasserting doCleanups(), then setUp(). Set profile_roots={"empty":root/"project"}, bootstrapthatdir; _configure_environment(); _install_runtime() (no MCPfixturelaunch). Declared _run(argv,cwd,timeout=30,extra_env=None,input_text=None) returnsdict exit/stdout/stderr/timed_out/reaped andtiming/fallbackfacts; _service_command(args,timeout=90), _service_status() samerecords. command/environment/root/bootstrap/runtime and evidence/_save_evidence() are teststate/API. Mark service_maybe_started=True BEFOREstart. Public service sethostname127.0.0.1, availableport1–65535, password mcp-list-test-password; start/status. Use Basicusernameopencode. Coordinatorbindsfrozenhelper/runtimehashes.

CreateownedGitprojectwithsyntheticemptycommit, subdirectory, separateplainoutsidedirectory. Install/hashverifyapprovedruntimeinCLIlaunchdirs. GET /api/location?location%5Bdirectory%5D=DIR returns {directory,project:{id,directory,canonical}}; root/subdirsameprojectID, outsidediffers.

SESSLIST01 beforeseed, fromroot: P session list; P session list --format json. exit0/stderrempty, stdout zero bytes and []+LF respectively.

SeedPOST /api/session {title,location:{directory:DIR}} =>200 {data:SessionInfo}. Create100root,1subdir,1outside; includeCR/LF/TABtitle. Child: GET /api/experimental/session/PARENT/export =>{data:{info,messages:[]}}; clonefullinfo, replaceidfreshses_…, title, addparentID:PARENT; POST /api/experimental/session/import {info:CLONE,messages:[],location:{directory:ROOT}} =>200 {data:SessionInfo}. Coordinator verifiesfixture before finalassertions; do notskipifsetupfails.

SESSLIST02–03 fromsubdir run: default P session list; --format json; --format json --max-count 1; --max-count 101. Expectedeligiblecounts100/100/1/101, descending (time.updated,id), excludesoutside/child, includesroot/subdir. Public reference GET /api/session?project=PROJECT&parentID=null&order=desc&limit=101 =>{data:[SessionInfo],cursor:{...}}. Expectedselectionalsofromknowncreatedfixturemetadata, notlistoutputoracle.

JSONrowexactfields id,title,updated,created,projectId,directory; prettyJSON+LF. Table noheader: ID TAB title(CR/LF/TAB→spaces) TAB localeupdateddate LF. Exactlocaleoracleawaitscapture; public Date/Intl tool allowed, noproductionformatterimports.

SESSLIST04 holdownedloopbacksocketboundnotlistening; P session list --server URL withsyntheticpasswordenv asneeded. Capturemustsettleexit/stderr/logical Could not reach server at URL; no guesseddiagnostics.

SESSLIST05 retainpartial/allCLI/HTTP/seed/config/sessionfacts, unchangedmetadata/config, GET /api/session/active =={"data":{}}, serviceidentity andcleanup. Useexistinghelperbounds CLI30s/HTTP10s/service90s/poststop10s. Stdlibunittest onlyneworderedtest; coordinatorcapture/oracleaddendum, focusedrun/checks/OSaudit/review. FourparameterresidualsremainM0.29; no pager/platform/nativeparity claim.

## v1.0.1 — capture gate passed; final test authorized

Initialcapture is notfinalacceptance; sevenCLI scope unchanged. Child publicexport/import HTTP200, requestedparentID; requirechild.time.updated greaterthan everyeligible root updatedtimestamp so itwouldrankfirstifnotfiltered. Referenceproject/parentnull list exactly101seededrootIDs.

SessionInfo returnedfields id,projectID,cost,tokens,time{created,updated},title,location{directory}. Sortexpectedcreatedfixturemetadata by(updated,id)descending, notcreationdelays. JSONrowexactfieldorder id,title,updated←time.updated,created←time.created,projectId←projectID,directory←location.directory; two-spacepretty+LF.

Table expecteddates via suppliedBun public Date/Intl under LANG=LC_ALL=C.UTF-8,TZ=UTC; captureconfirmed resolvedlocaleen-US/timeZoneUTC, verifytheseprerequisites. No productionformatterimport. EachCR/LF/TABtitlechar becomesone space. Emptytable stdoutzero bytes, emptyJSON[]+LF, exit0/stderrempty. Seededoutputs exit0/stderrempty, counts100/100/1/101, identity/filter/preservation/cleanup gatesunchanged.

Refused explicitURL: exit1, stdoutempty, stderr EXACT Could not reach server at URL+LF; substituteownedURL, noErrorprefix/extradiagnosticlines. No unresolvedfixturemaybeskipped.

## v1.0.2 — complete test-side operation

Compose test_mcp_list.TestMcpList("test_three_profiles"); register outer cleanup asserting inner.doCleanups() is True immediately, then inner.setUp(). Use declared fields root (disposable), artifact_dir (retained outside root), environment (after _configure_environment), command/runtime (after _install_runtime), bootstrap, evidence and evidence_path. _save_evidence() takes no arguments. Keep existing evidence namespaces; add session_list. Set evidence_path=artifact_dir/"session-list-public-evidence.json" and save after milestones/failures.

Before install: profile_roots={"empty":root/"project"}, bootstrap that path; _configure_environment(); _install_runtime() ONCE. Owned config is bootstrap/opencode.json. Create subdir/outside under root; copy approved bunfig/tsconfig bytes and dependency symlinks there from runtime inputs; do not repeat installer or overwrite existing profile configuration. Mark service_maybe_started=True before start. Existing cleanup stops/checks service/config and removes roots; coordinator supplies OS generation observations. Parse service status stdout as one owned HTTP URL+LF, trailing slash optional.

A SMALL stdlib urllib GET/POST adapter is authorized; it is not a new process runner/lifecycle. Basic opencode:mcp-list-test-password, JSON bodies, 10s request timeout. Retain status/body/timing, including HTTP errors/partial/transport failures, before propagation. No hidden HTTP helper is required.

Public endpoints: GET /api/location?location%5Bdirectory%5D=DIR; POST /api/session {title,location:{directory:DIR}} returns {data:SessionInfo}; GET /api/session/ID WITHOUT location query returns {data:SessionInfo} for complete before/after preservation. GET /api/experimental/session/PARENT/export returns {data:{info,messages:[]}}; clone full info, replace ID/title/add parentID; POST /api/experimental/session/import {info:CLONE,messages:[],location:{directory:ROOT}}. Verify returned child parentID and rank. GET declared project/top-level list, retain child/outside detail separately. GET /api/info is flat {pid,version,urls}; GET /api/session/active is {"data":{}}. Capture complete snapshots before/after listing. All v1.0.1 oracles and seven cases remain unchanged.

## v1.0.3 — precise date and operation input clarification

Seven cases unchanged. Exact timestamp oracle is supplied Bun public new Date(updated).toLocaleString() with NO arguments/options, same declared environment, verify en-US/UTC. Includes DATE AND TIME, e.g. 11/11/2026, 8:35:04 AM; default Intl.DateTimeFormat().format(...) is date-only and not this oracle.

All ROOT_* coordinator inputs come from parent os.environ or declared inner.runtime fields, never clean inner.environment. Read failures preserve known HTTP status, elapsed and available response bytes, including IncompleteRead.partial when present, before propagation. Record read failure explicitly; partial body is not complete response. No new application fault scenario or production requirement.

Coordinator launch operation: from C/rust/e2e, PYTHONPATH contains absolute tests/cli-mcp and tests/cli-session paths; python3 -B -m unittest discover -s tests/cli-session -p test_session_list.py -v. Service helper args exclude service prefix: ['set','hostname','127.0.0.1'], ['set','port',str(nonzero_owned_port)], ['set','password','mcp-list-test-password'], then ['start']; setters/start use timeout90, mark service_maybe_started beforestart, status via _service_status(). bootstrap is only Path field assignment; no callable bootstrap operation.
