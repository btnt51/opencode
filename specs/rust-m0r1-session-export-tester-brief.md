# TESTER BRIEF v1.0.2 — M0.09: session export reference

Plan first. Own only tests/cli-session/test_session_export.py. No production/helper implementation/private-storage inspection. Normative public companions: specs/rust-m0r1-source-runtime.md and specs/rust-m0r1-session-list-tester-brief.md v1.0.3.

Import MODULE test_mcp_list; compose inner=test_mcp_list.TestMcpList("test_three_profiles"). Immediately register outer cleanup asserting doCleanups() True before setUp(). profile_roots={"empty":root/"project"}; bootstrap is that PATH field, never callable. _configure_environment(); _install_runtime() once. Fields root/artifact_dir/environment/command/runtime/evidence/evidence_path and _save_evidence() are declared. Use session_export namespace and retained artifact_dir/session-export-public-evidence.json; keep inherited namespaces.

Reuse _run(argv,cwd,timeout=30,extra_env=None,input_text=None), _service_command(args,timeout=90), _service_status(). Parent os.environ supplies ROOT_* and OPENCODE_BUN, not clean inner.environment. Source-status preflight suppliedcompleteargv exactstoppedLF; P --version opencode vlocalLF. Service args excluding service prefix: ['set','hostname','127.0.0.1'], ['set','port',str(ownednonzeroPORT)], ['set','password','mcp-list-test-password'], then ['start']; mark service_maybe_started beforestart. Parse status ownedURL+LF, slashoptional. Basic usernameopencode/passwordmcp-list-test-password; small urllib JSON GET/POST adapter authorized timeout10, preserve status/partial/error/body/timing.

SESSEXPORT01: POST /api/session {title:'EMPTY_EXPORT',location:{directory:bootstrap}} =>200 {data:SessionInfo}. GET /api/experimental/session/ID/export =>{data:{info,messages:[]}}.

SESSEXPORT02: clone completeinfo, set id ses_sessexport_nonempty, title NONEMPTY_EXPORT, metadata {marker:'SESSION_METADATA'}. POST /api/experimental/session/import {info:CLONE,messages:ARRAY,location:{directory:bootstrap}}. ARRAY exactly two records: first {id:'msg_sessexport_first',type:'user',time:{created:T},text:'TEXT_FIRST',metadata:{marker:'MESSAGE_METADATA'},files:[FILE],agents:[],skills:[]}; second {id:'msg_sessexport_second',type:'user',time:{created:T+1},text:'TEXT_SECOND',files:[],agents:[],skills:[]}. T is templateinfo.time.created numeric milliseconds. FILE={data:'RklMRV9NQVJLRVI=',mime:'text/plain',source:{type:'uri',uri:'file:///sessexport-owned'},name:'owned.txt',description:'FILE_DESCRIPTION'}. No role or sessionID/wrapper. Import200; verify canonical readback order/IDs/exactseedcontent.

Exactly four CLI calls: P session export EMPTY_ID; P session export ses_sessexport_nonempty; same plus --sanitize; P session export ses_sessexport_missing. Rawstdout UNWRAPPED {info,messages}, two-spacepretty+LF. Gate must settle all streams/exit; missing logicalmessage Session not found: ses_sessexport_missing.

SESSEXPORT03 sanitized: info.title [redacted:session-title:SID], info.location.directory /[redacted:session-directory:SID], info.metadata {redacted:'session-metadata:SID'}; usertext [redacted:text:MID], firstmetadata {redacted:'message-metadata:MID'}. Firstfile data'', source{type:'inline'}, name[redacted:file-name:0], description[redacted:file-description:0]; mime retained. Other values/IDs/order unchanged. SID/MID substitute actual IDs.

SESSEXPORT04 absentID fails withoutcreation. SESSEXPORT05 unchanged canonical exports/configbytes, GET /api/session/active {data:{}}, flat /api/info pid/version/urls stable. GET /api/session/ID gives {data:SessionInfo} forpreservation. Rawexpected additionallyassertseedfixture; never call production sanitizer. Use documented boundedcleanup, record partial/evidence before assertions. Exactlyone new stdlibunittest; no inheritedtests. Coordinator runs capture, focusedsuite/checks/OSaudit/review. Fourparamresiduals M0.29; no wholeCLI/platform/native/import qualification.

## v1.0.2 — capture passed; final writing authorized

Four CLI cases unchanged. Initial capture is not acceptance. Raw empty/history require exit0/stderrempty/stdout exactly verified canonical HTTP transfer data serialized indent2, ensure_ascii=False, plus LF; unwrapped {info,messages}. Preserve canonical property order, not import input key order. Before using canonical bytes, independently verify declared two user IDs/types/order/timestamps/text/metadata/full first-file payload against v1.0.1 fixture.

Sanitized requires exit0/stderrempty and all declared replacements applied to verified canonical raw data; other fields/order/MIME retained, filedataempty/sourceinline. Missing requires exit1/stdoutempty/stderr EXACT Session not found: ses_sessexport_missing+LF, then GET missing ID404.

For explicit no-creation evidence, before/after GET /api/session?project=ENCODED_PROJECT_ID&parentID=null&order=desc&limit=20 returns {data:[SessionInfo],cursor:{...}}; require exactly both seeded IDs, no newCLIcase. Canonical exports/config unchanged, active empty, identity stable, cleanup/check gates unchanged.
