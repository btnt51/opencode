# M4.04 public test operation v1.0.2

The tester authors runnable integration tests. AST/static-only limits the tester's own execution; root runs the resulting applications/tests. Static case-ID assertions cannot substitute for the twenty-one runtime calls.

The test owns a ThreadingHTTPServer bound to 127.0.0.1:0. Agent base URL is http://127.0.0.1:PORT/v1. Accept POST /v1/chat/completions JSON, record messages/tools/model. First request of each case returns the assigned patch call; matching role-tool/callID continuation returns PATCH_DONE. Select latest fresh user prompt requesting continuation before checking retained tool history; respond NEXT_DONE to that fresh prompt.

HTTP200 Content-Type text/event-stream. Emit `data: JSON\n\n` records and finish `data: [DONE]\n\n`. Common JSON fields id:"fixture", object:"chat.completion.chunk", created:1, model:"gpt-native-patch". First choices entry index0/delta role assistant plus tool_calls [{index:0,id:"call-CASE",type:"function",function:{name:"patch",arguments:JSON-encoded {patchText:COMPLETE_CASE_PATCH}}}], finish_reason:null. Second choices entry delta:{} / finish_reason:"tool_calls", usage prompt_tokens10/completion_tokens5/total_tokens15. Text response first delta {role:"assistant",content:"PATCH_DONE" or "NEXT_DONE"}, second finish_reason:"stop", same common/usage fields. The server and Agent exist only when root invokes the test.

Formatter configuration file is absolute and outside the reset project. JSON:

```json
{"formatter":{"upper":{"command":["ABS_PYTHON","ABS_SCRIPT","upper","$FILE"],"extensions":[".fmt"],"environment":{"FMT_LOG":"ABS_LOG","FMT_VALUE":"FORMATTER_ENV"}},"partial":{"command":["ABS_PYTHON","ABS_SCRIPT","partial","$FILE"],"extensions":[".partial"],"environment":{"FMT_LOG":"ABS_LOG"}}}}
```

Substitute real owned absolute paths. Inherit FMT_LOG=ABS_LOG, FMT_VALUE=INHERITED before start and restore afterwards. Script argv1 mode/argv2 filename. Log before action {mode,target:absolute,cwd:absolute,value:FMT_VALUE}; upper reads UTF8, strips leading BOMs, converts CRLF→LF, uppercases, writes no BOM/exit0; partial writes PARTIAL\n no BOM/exit23. Reset log every case. Record readonly script/config hashes, full configMap {formatter:MAP}, inheritedEnvironment and paths in manifest. None-policy agent omits formatter flag.

Each declared body becomes a complete patchText with exact Begin/End framing. Case11 uses the exact literal wrapper and case12 the malformed literal. Per case independently clear project children, reconstruct declared initial files/directories, empty log, create fresh session, prompt resume:false, resume, history. Every recoverable error then receives a fresh same-session continuation prompt/resume/history. Capture partial actual results even on failure, save before assertions, and close the actual owned Agents explicitly with independent cleanup.
