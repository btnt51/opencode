# TESTER BRIEF v1.0.2 — M0.11: session delete reference

Plan FIRST; own ONLY tests/cli-session/test_session_delete.py. No production/helperimplementation/private-storage inspection. Normative PUBLIC companions: source-runtime, M0.08 tester v1.0.3, M0.09 tester v1.0.2 typedfixture, M0.10 tester v1.0.3 publication rule. Coordinator runs apps/tests only; ASTstatic allowed.

Import MODULE test_mcp_list; compose inner=TestMcpList("test_three_profiles"); immediately register outercleanup asserting inner.doCleanups() True, then setUp(). profile_roots={"empty":root/"project"}; bootstrap that Pathfield. _configure_environment(); _install_runtime() ONCE. ROOT inputs from parent os.environ/declaredruntime, notcleanchildenvironment. Use _run(argv,cwd,timeout=30,extra_env=None,input_text=None), _service_command(args,timeout=90), _service_status(). Fields root/artifact_dir/environment/command/runtime/evidence/evidence_path; _save_evidence() noargs. Preserve inheritednamespaces, add session_delete namespace/retained artifact evidence path. Supplied sourcepreflightargv exactstoppedLF, P --version opencode vlocalLF.

Reserve ownnonzeroport through setters thenclose beforestart. Serviceargs exclude P/service: ['set','hostname','127.0.0.1'], ['set','port',str(PORT)], ['set','password','mcp-list-test-password'], ['start']; markservice_maybe_started BEFOREstart. Require success/status exactownURL+LF, slashoptional. Basic opencode/mcp-list-test-password; tiny urllibJSONadapter HTTP10s authorized preservingstatus/body/partial/readerrors beforefailure. Existingcleanup handlesownservice/root; coordinatorOSwitness.

Publicfixture: POST /api/session {title:'KEEP_TEMPLATE',location:{directory:bootstrap}}=>200{data:SessionInfo}. GET /api/experimental/session/TEMPLATE/export=>{data:{info,messages:[]}}. Clone completeinfo, import POST /api/experimental/session/import {info,messages,location:{directory:bootstrap}}=>200. Target ses_sessdelete_target/title DELETE_TARGET, sentinel ses_sessdelete_keep/title KEEP_TYPED; messages M0.09 exact2user/file fixture but distinctIDs msg_sessdelete_target_first/second and msg_sessdelete_keep_first/second. Sessionmetadata markerSESSION_METADATA; message/file/text fields exactlydeclaredM0.09. Child ses_sessdelete_child/title DELETE_CHILD, info.parentID='ses_sessdelete_target', messages[]. T=template.time.created.

Verify typed histories/messages/order/file independently, childparent via export/details; GET /api/session?parentID=ses_sessdelete_target&order=desc&limit=20 contains exactlychild. Retain allfour canonicalexports. Topinventory GET /api/session?parentID=null&order=desc&limit=20 beforeexacttemplate/target/sentinel.

TWO calls: P session delete ses_sessdelete_target, thensameagain. SESSDELETE01–02: firstsucceeds, target+child GET /api/session/ID AND /api/experimental/session/ID/export404. SESSDELETE03 repeatabsentfails/norecreation. Exactstreams/exits awaitcaptureaddendum BEFOREdependentassertions. SESSDELETE04 template/sentinelexports structurallyidentical aftereach; topinventoryexacttemplate/sentinel, active GET /api/session/active {data:{}}, flat /api/info identitystable, configbytesunchanged.

CompleteoriginalJSON/CLIresults PRIVATE/hashbound regardlessfilenames; coordinator publishes separate recursive sanitized projections including ALL nested service/preflight/cleanup/fallbackstderr. Retain actual lifecycle/timeout/reap/partial/error facts, declaredlogicaldiagnostics, completeprivateoriginals. CLI30s/HTTP10s/service90s/poststop10s; boundedfallbacks. No newrunner/framework/dependencies.

From C/rust/e2e suppliedPYTHONPATH cli-mcp:cli-session, stdlibdiscover test_session_delete.py exactlyone test; no inheritedtest discovery. ThreeparamresidualsM0.29; no native/fullcommand qualification.

## v1.0.1 — captured oracle; final writing authorized

Initial capture is not final acceptance. TWO calls unchanged: existing target exit0/stdout EXACT "Session ses_sessdelete_target deleted\n"/stderr empty; repeat sameID exit1/stdout empty/stderr EXACT "Session not found: ses_sessdelete_target\n". LF is newline. Target ANDchild detail/export each404 after EACHcall. Beforedeletion verify childparentID and targetchildlist exactlychild. Typedhistories/order/file checked independently; template/sentinelexports unchanged aftereach; declaredinventorytransition/configpreserved/activeempty/identitystable. OriginalevidenceJSONPRIVATE/hashbound, coordinator publishes recursively sanitizedprojection; NO test sanitizer/newframework/additionalcases/parameter-scopechange. GO forfinaltestwriting.

## v1.0.2 — public helper record clarification

Analyst confirms _run, _service_command and _service_status return code key EXACT 'exit' (not exit_code), with stdout/stderr/timed_out/reaped and lifecycle/timing facts. No scope/oracle change. Setup order remains cleanup registration THEN inner.setUp() BEFORE root access. Preserve original HTTP body/partial bytes and status/errors; exact M0.09 file URI remains file:///sessexport-owned.

### Public helper record contract (v1.0.2)

_run/_service_command/_service_status return dict keys: process_started (bool launchsucceeded), exit (actualreturncode orNone), stdout/stderr (text), timed_out/reaped (bool), signal (positive terminatingsignal orNone), elapsed_seconds (duration), completed_monotonic (completiontimestamp), completed_at_utc (UTCstring). Launchflag process_started, NOT started. Negative exit denotes signaltermination. Preserve supplemental timeout/fallback fields. No scopechange.
