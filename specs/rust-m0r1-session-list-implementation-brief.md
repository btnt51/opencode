# IMPLEMENTATION BRIEF v1.0.3 — M0.08: session list reference

SESSLIST01 empty formats; SESSLIST02 project/top-level filtering/order; SESSLIST03 limits/formats; SESSLIST04 refused connection; SESSLIST05 evidence/cleanup.

One ordered unittest/owned service. Seven CLI invocations: empty default table+JSON; seed101 eligible top-level sessions (100projectroot,1subdir), one outside decoy and one child, then seeded default table/default JSON/JSON max-count1/table max-count101; one explicit--server refused. No models/tools.

Source selects current PROJECT (notdirectory), parentID null, order updated/id descending, default100. JSON projects exactly id,title,updated,created,projectId,directory with prettyJSON+LF. Empty table emits zero bytes; JSON[]+LF. Non-TTY table noheader, tabs between ID/sanitizedtitle/localeupdateddate, title CR/LF/TAB replacedspaces. Pager excluded.

Child seed via public experimental export of empty existingparent, clonecompleteinfo withfresh ses_ ID/title/parentID, importmessages[] atprojectroot; verifyparentID and exclusion beforefinalassertions. No empty-fork shortcut, omitted child or privateDB seed. Import onlyfixture preparation, notbroadimportqualification.

Tester owns only C/rust/e2e/tests/cli-session/test_session_list.py. Reuse frozen TestMcpList process/env/service/cleanup interfaces; no newrunner/framework. Compose moduleclass, register cleanupasserting doCleanups before setUp. Override profile_roots={'empty':root/'project'}, bootstrapthatdir; configureenvironment/installruntime; no MCPfixture launches. Root owns capture/docs/evidence/matrix/OS/Git.

Capture gate beforedependenttestassertions: verifychildimport, locale timestamp rendering andrefusedstreams/exit (source logical Could not reach server at URL). SettleBOTHbriefs viaaddendum. Public Date/Intl tools allowed, productionformatterimports prohibited.

Acceptance: default100 dropsoneof101eligible; explicit1 newest; explicit101 all. Ordering frompublic updated/id metadata, notassumedcreationdelays. Includesameprojectsubdirectory, excludeoutside/child. Sessions/config unchanged andactiveexecutionempty.

Checks: planfirst, sevenCLIcorpus, AST/diff, canonicalBuncheck, OScleanup, finalreview; CLI30s/HTTP10s/service90s/poststopnonrunning10s; boundedactualfallbackfacts/partialevidence. Bind unchangedhelpers/runtimeSHA.

Fouroriginal standalone/server/maxCount/format residual cells retainunprovenvariants M0.29 (aliasn, invalidboundaries/types/repeats/standalone/generalparsing). Bind exactaccepteduses separately; original operations/variants unchanged. No pager/platform/nativeparity claim.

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
