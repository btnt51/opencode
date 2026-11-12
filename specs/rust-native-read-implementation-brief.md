# M4.01.a implementation brief v1.0.3

FILE01–06: integrated native ordinary-text/directory read. Implement first → native corpus → identical original registered-tool inputs → checks/review/commit. Child M4.01.a only; parent media/PDF, alternate-filename matching, instruction discovery and exhaustive platform/filesystem semantics stay open.

FILE01: add opt-in --tool-policy read, logical accounting only. Advertise ONE tool read, args {path:string,offset?:nonnegative-integer,limit?:nonnegative-integer}. Preserve shell/echo/none/defaults. Explicit trusted-host READ-ONLY access accepts relative/absolute caller-authorized paths including external owned paths; no invented root whitelist/sandbox claim.
FILE02: match ordinary source text semantics: UTF8 replacement, small unpaged files, explicit pages, paged CRLF normalization, blank/trailing lines, 1-based numbering, offset/limit0 defaults, max2000 lines,50KiB page cap,2000-character line clipping. Unicode required; exhaustive surrogate-boundary clipping unqualified. NUL nonmedia fails binary.
FILE03: read directories, directory-first then locale-compatible name order for declared ASCII corpus, / directory suffix, symlink type, offset/limit/next.
FILE04: missing/binary/offset/invalid/special-file errors are correlated recoverable tool results; media unsupported explicitly; no writes or subprocess-based reads.
FILE05: read-only tool.completed adds output:object/isError:boolean alongside existing sessionID/itemID/callID/name read/content:string. Success output AND exact model content normative in public-corpus companion. Error output {type:"error",code,message}; content=message/isErrortrue. Persist matching roletoolcontent/callID, provider receives content only (no event-only properties), model continues. Existing echo/shell events unchanged.
FILE06: eight finite groups in companion; sameprocessnextrequest aftererrors; inputs and actualsnapshots beforeassertions; filesystem unchanged.

Ownership ONLY rust/cli/src/agent.rs, rust/cli/src/agent/logical.rs, NEW rust/cli/src/agent/read.rs. No dependencies/bridge-host execution/HTTP/TUI/generalregistryrewrite. Inspect original read implementation as relevant technical context when needed; exact examples companion normative. Tester owns ONLY rust/e2e/tests/native-read/test_read.py, not yours toread/edit. Othersworkworkspace, preserve edits; essential extraownership ask beforeedit.

Root supplies persistent /tmp project outside repository; owns original Session/ROOTH comparison with model toolcapabilities true/steps2/title+compactiondisabled and explicitfixturepermissions. Do NOT substitute raw filesystem HTTP for read tool paging. Root validates native/original/affected shell-echo-none regressions, fmt/clippy/Cargo/canonicalBun/review. No pre-reference campaign. Media/attachments/fuzzy/instructions/M4.08 stay open. Read public-corpus examples for exact shape/content/error paths; no testcase/source leaks to tester.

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
