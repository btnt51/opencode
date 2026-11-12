# M4.03.a public tester brief v1.0.1

WRITE01–06;20calls in shared rust-native-write-public-corpus.md. Formatter behavior excluded here, M4.03.b next, parentPARTIAL. Own ONLY /home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e/tests/native-write/test_write.py. PLAN FIRST. Author RUNNABLE black-box integration tests; YOU only ASTchecksource, ROOT executes apps/tests. No production/helper/other-test source/diff inspection.

APPROVED IMPORT/CALL ONLY test-support Agent API in rust-native-jsonl-agent-api.md. Use public native-jsonl-test-operation companion plus M2A public contract02/04/07,M3C03–04. Import Agent via documented module path; do not open/search/introspect helper implementation. Reuse transport, no new IPC driver/framework. Its source alias is approved; constructor/start/send/close/observations only.

Inputs ROOT_WRITE_RUST_BIN/BUN/HOST/PROJECT_DIR/ARTIFACT_DIR suppliedabsolute. Launch agent --db freshABS_DB --directory ROOT_WRITE_PROJECT_DIR --base-url LOCAL_PROVIDER/v1 --model fixture --bun ROOT_WRITE_BUN --host ROOT_WRITE_HOST --step-accounting logical --restart-recovery managed --tool-policy write --max-steps4 --timeout-ms5000 (use separated argv flag/value). One reusedwriteagent/freshSession eachcase, separatenoneprocess/freshDB. Own/registerAgent beforestart, cleanupindependentlyfinally beforeREADY/failures. Invocation≤10s and close/reap≤10s; retainactualpartials/errors. Neverdeletepersistentrootbeforeoriginalcomparison.

Schemasobject/additionalPropertiesfalse; write requires path:string,content:string; edit requires path:string,oldString:string,newString:string, optionalreplaceAll:boolean(defaultfalse). Executionignoresunknowns. LocalOpenAI SSE one named toolcall choicesindex0/finish tool_calls/DONE; next matchingroletool result/callID→WRITE_DONE/stop/DONE. Exactly2requests perordinary/errorcase; errors thenfreshtextNEXT_DONE withfreshrequest SAMEsession/process. Explicitresume:false thenresume.

Event tool.completed sessionID/itemID/callID/name/content/output/isError/optionalmetadata. Historycontent/callIDmatches; providerexcludesmetadata/output/isError. Exactsuccess/errors/patches annex. Edit metadata.files == output.files. No extra metadata assertion for write/errors.

Reset EACHcase to immutable recipe beforeNative; serialize reset recipe, resolvedABSpaths, literalargs and independentlyexpected output/content/afterbytes/errors BEFOREassert. Root repeats SAME18mutations/errors onoriginal afterindependentreset;2noneguards native-only, notsourcepermissionparity. Record actual complete before/after bytes/hash/types inclownedexternalpath, output/history/provider windows, semantic patch apply to expectedbytes. Success onlydeclaredtarget/parents; errors/noneunchanged. Preservefailureobservationsfinally, missinghistory explicitunavailable, originalfailureunmasked, allresourcecleanupcontinues.

Manifest {version,cases}, eachcaseID/tool/arguments/expected/resetRecipe/observed; root original registeredSession/ROOTHtoolsTRUEsteps2/title+compactiondisabled/ownedpermissions. .txt/noenabledformatter. No rawfilesystemAPI substitute. Do notreadoriginalcaptures. No keys/dotenv/externalproviders. No morecases/framework.

## Patch application domain clarification (v1.0.1 unchanged)

Edit patches describe BOM-free decoded text. Strip one leading BOM before applying
patch; restore separately required BOM afterward and UTF8 encode to verify exact
expected bytes. Case14 applies to one\r\ntwo\r\n and yields Я\r\nend\r\n,
then restore one UTF8 BOM. CR characters remain in patch payload; patch structure
uses LF. Preserve CR rather than using splitlines that removes it. The conventional
\ No newline at end of file marker follows the affected old/new payload line
lacking LF and is metadata, not file content. Case18's final old/new lack LF;
application preserves that absence. Headers/hunk separators/markers are not content.
No new cases, filesystem behavior or ownership changes.
