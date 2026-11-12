# M4.01.a tester brief v1.0.3

FILE01–06: eight public groups and exact output examples in rust-native-read-public-corpus.md. Ordinary text/directory only; parent media/PDF/filenamefallback/instructions/exhaustive platforms remain open. Own ONLY rust/e2e/tests/native-read/test_read.py; PLAN FIRST, ASTonly, ROOT executesapps. No production/helper/other-test/privateDB inspection.

Launch ROOT_READ_RUST_BIN agent --db freshABS_DB --directory ROOT_READ_PROJECT_DIR --base-url LOCAL_PROVIDER/v1 --model fixture --bun ROOT_READ_BUN --host ROOT_READ_HOST --step-accounting logical --restart-recovery managed --tool-policy read --max-steps 4 --timeout-ms 5000. Rootsupplies paths and ROOT_READ_ARTIFACT_DIR. Project is persistent owned /tmp outside repository; do notdelete untilROOToriginalcomparison. PerprocessuniqueDB. No keys/dotenv/externalmodelcalls.

Read APPROVED publicoperation companion rust-native-jsonl-test-operation.md and M2A publiccontract sections02/04/07 plus M3C publiccontract03–04 (superseding older readiness/interrupt semantics). SingleJSONLdispatcher includingREADY/replies/events; immediatecleanup beforeREADY; currentSession/itemID/eventwindows; actualreceipt beforedisk; pipes/readers closed andallagentsreaped≤10s.

Create freshSession percase; uniqueitemIDs, prompt resume:false, resumeafteradmission. Local OpenAI SSE firstresponse calls read with exactcaseargs/index0/tool_calls/DONE; nextrequest has matching persistedtoolcontent, return FILE_DONE/stop/DONE. Exactly2providerrequests perordinary/errorcall,no retry. Aftererrors newtextprompt→NEXT_DONE in SAMEprocess with freshproviderrequest/history/liveness proof.

Completion {event:"tool.completed",sessionID,itemID,callID,name:"read",content:string,output:object,isError:boolean}; success/error exactfields/text in companion. History roletoolcontent equals eventcontent/callID; no event-only output/isError fields injected into providermessages. No file-output streaming requirement.

Read policy trusted-hostread-only relative/absolute/external callerpaths, NOTsandbox. Freshnone-policyagent neitheradvertises/norexecutesread, preserveexistingprotocolfailurethenNEXT_DONE, no contentleak. Ordinaryinvoke≤10s/native start≤10s(close≤10s); rootOSwitness. Save inputs/observedresults/history/providerrequests/snapshots BEFOREasserts, separate expected vsobserved, preservepartials/status/errors andactualcleanup.

Emit original-comparison-inputs.json incrementally BEFOREassertions: exactcaseID,arguments,fixturepaths/environment, independentlyexpected output/content/error andactualnativeevent/content/history; filesystemrecipe/bytehash/type/linkbefore+after. Root runs samecases through original REGISTERED read andcleanspersistentproject afterward. Do NOT inspectoriginalsource/privatecaptures. Source steps2/toolcapabilitiesTRUE; original publicoperation details companion. Invalidargument comparison class only; explicitmediachild difference, nofakeparity.

## Literal advertised arguments v1.0.3

Toolname read, requiredkey path (NOTfilePath); optional offset/limit nonnegativeintegers.
Functional JSONSchema:
```json
{"type":"object","properties":{"path":{"type":"string"},"offset":{"type":"integer","minimum":0},"limit":{"type":"integer","minimum":0}},"required":["path"],"additionalProperties":false}
```
Example {"path":"cases/unicode.txt","offset":2,"limit":2}. Ignore unknown properties at execution while retaining the advertised additionalProperties:false schema. Validate known fields.
Descriptions/nonfunctionalmetadata neednotmatchexactly. No newpathlengthconstraint/blankpathcase introduced. Existingcases/outputs/defaults/comparison unchanged.

## v1.0.3 original comparison correction — FILE01/FILE05

Unknown properties are ignored at execution; schema remains additionalProperties:false.
Known-field type/range validation still applies. For {"path":"cases/unicode.txt","extra":true},
return success isError:false, normal FILE_DONE continuation, matching durable content,
exactly two provider requests, and unchanged fixture bytes.

Structured output (substitute ABS_PROJECT):
```json
{"type":"file","uri":"file:///ABS_PROJECT/cases/unicode.txt","name":"unicode.txt","content":"alpha\r\nЯ🙂\r\n\r\nlast\n","encoding":"utf8","mime":"text/plain"}
```
Model-facing content as JSON string:
```json
"Read file cases/unicode.txt, lines 1-4\n1: alpha\r\n2: Я🙂\r\n3: \r\n4: last"
```
Negative offset remains INVALID_ARGUMENTS. Original/native comparison requires the
same rejection class; source detailed diagnostic and native sanitized wording differ.
This replaces one existing case expectation; scope, ownership and other cases unchanged.
