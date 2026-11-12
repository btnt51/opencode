# Native read public corpus and examples v1.0.3

Scope: FILE01–06 ordinary read, child M4.01.a. Paths literal inputs, owned project
outside repository, no AGENTS.md. Snapshot fixture bytes/types/link targets before
and after. No broad path removal or expected-values fitted to Rust output.

## Eight finite groups

1. Unicode/page/empty: cases/unicode.txt UTF8 bytes alpha\r\nЯ🙂\r\n\r\nlast\n.
   path cases/unicode.txt, offset2/limit2 → text-page content "Я🙂\n", offset2,
   truncatedtrue,next4. Empty .txt withoutpaging → empty UTF8 file. invalid.txt
   bytes41/FF/42/0A, offset1/limit10 → content A�B, notbinary.
2. Lines: lines.txt L0001+LF through L2200+LF. offset1/limit3000→2000lines,
   truncatedtrue,next2001; offset2001/limit3000→200lines/truncatedfalse.
3. Bounds: wide.txt 200lines of300 x+LF; offset1/limit2000→170lines,
   content51169 UTF8 bytes,next171,truncatedtrue. long.txt 2001q+LF paged→2000q
   plus "... (line truncated to 2000 chars)".
4. Directory cases/dir has d/,a.txt,b.txt,link symlink to fixturetext.
   offset2/limit2→a.txt,b.txt,next4/truncatedtrue; offset4/limit2→link symlink,
   truncatedfalse. Preserve / suffix and directory-first order.
5. Relative/absolute paths: space name.txt, external owned .txt and symlink to
   owned text; exactcontent. Relative paths useconfiguredproject. These are
   authorized reads, not escape-denial tests.
6. Missing uniquelynamed path→NOT_FOUND; NUL .bin→BINARY_FILE; empty.txt offset2→
   OFFSET_OUT_OF_RANGE("Offset 2 is out of range for this file (0 lines)");
   owned FIFO→UNSUPPORTED_TYPE withoutblockingopen.
7. Negativeoffset→INVALID_ARGUMENTS; unknown properties are ignored, producing normal unpaged success; realPNG→UNSUPPORTED_MEDIA
   (intentional nativechildlimit, notoriginalmediaequivalence).
8. Freshnone-policyagent guard/contentnonleak, NEXT_DONEaftererrors; everyfixture
   bytes/types unchanged. Capturepercaseexpected/nativeobservations separately.

## Complete success objects and model content

For cases/space name.txt containing hello+LF:
```json
{"type":"file","uri":"file:///ABS_PROJECT/cases/space%20name.txt","name":"space name.txt","content":"hello\n","encoding":"utf8","mime":"text/plain"}
```
Use actual normalized absolute fileURI and percentencoded path; name isrequested
basename; .txt MIME text/plain. Modelcontent exact, NO finalLF:
```
Read file cases/space name.txt, lines 1-1
1: hello
```
Emptyfile content:""; modelcontent `Read file cases/empty.txt, 0 lines`.

Unicode page object:
```json
{"type":"text-page","content":"Я🙂\n","mime":"text/plain","offset":2,"truncated":true,"next":4}
```
Modelcontent exact (line3 ends space), no finalLF:
```json
"Read file cases/unicode.txt, lines 2-3\n2: Я🙂\n3: \n[Output truncated. Continue reading with offset: 4]"
```
Completedpage truncatedfalse, next omitted. 1-basednumbering/CRLFnormalization,
blank/trailinglines, zerooffset/limit defaults, cap2000lines/50KiB, lineclip2000chars.
OrdinaryUnicode required; exhaustive surrogate-boundary clipping unqualified.

Directory page:
```json
{"type":"list-page","entries":[{"path":"a.txt","type":"file"},{"path":"b.txt","type":"file"}],"truncated":true,"next":4}
```
Entries relative names, notabsolute/projectprefixed. Directory{"path":"d/","type":"directory"};
symlink{"path":"link","type":"symlink"}. Modelcontent nofinalLF:
```
Read directory cases/dir, entries 2-3
a.txt
b.txt
[Output truncated. Continue reading with offset: 4]
```
Emptydir output{type:"list-page",entries:[],truncated:false}; content
`Read directory INPUT, 0 entries`.

## Error output/content

output{type:"error",code,message}; content=message; isErrortrue. Success isErrorfalse.
NOT_FOUND `File not found: INPUT` literalinput.
BINARY_FILE `Cannot read binary file: RESOURCE`.
UNSUPPORTED_TYPE `Path is not a file or directory: RESOURCE`.
UNSUPPORTED_MEDIA `Unsupported media file: RESOURCE` (nativechildlimit).
INVALID_ARGUMENTS `Invalid read arguments`.
OFFSET_OUT_OF_RANGE asabove, nopath.
RESOURCE: normalizedprojectrelative internal path, absoluteexternal, /separator.
Headers useliteralINPUT. Noarbitrarypathstripping.

## Original registered-tool comparison (ROOT operator only)

Use ROOTH publicprofile specs/fixtures/rust-m0r1-root-tui-h/provider-contract.md:
MERGE steps2 and providers.rooth.models.local.capabilities.tools=true (textinput/output),
title disabled, compactionauto false. Builtin provider package, no installation.
Activate encoded location via GET /api/integration then /api/plugin; requireactive
opencode.config.agent/provider. Create POST /api/session→200{data:SessionInfo}:
```json
{"agent":"rooth","model":{"providerID":"rooth","id":"local"},"location":{"directory":"ABS_PROJECT"},"permissions":[{"action":"*","resource":"*","effect":"allow"}]}
```
POST /api/session/ID/prompt {text:CASE,resume:true}→200{data:UserInboxItem}.
Localprovider emits same read/args then FILE_DONE. GET
/api/session/ID/message?order=asc&limit=100→200{data:[Message...],cursor:{...}}.
Match callID/name insideassistant.content:
```
{type:"tool",id:CALL_ID,name:"read",state:{status:"completed",content:[{type:"text",text:MODEL_CONTENT}]}}
```
Error state.status error with state.error.message. Requiresubsequentcompleted
FILE_DONE assistant; allowunrelatedbookkeeping. Comparegroups1–6 content/page
semantics where supported; invalidargs rejectionclass only; record explicitmedia
childdifference. Native structuredoutputs independentlycheckedagainstfixtures.
Neveruse rawfilesystemAPI asread-toolpagingparity; rootretainsoriginalresponses
privately and reconciles actualspecial-file/error differences explicitly.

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
