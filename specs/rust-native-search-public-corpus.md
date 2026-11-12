# M4.02 shared public search corpus v1.0.2

Both tools: object, required pattern:string, additionalProperties:false. Glob optional path:string,hidden:boolean,limit:integer minimum1. Grep optional path:string,include:string,literal:boolean,caseSensitive:boolean,limit:integer minimum1; grep pattern minLength1. Defaultpath '.', glob treats path strings 'undefined'/'null' as omitted. Defaultlimit100,literalfalse,caseSensitivetrue,hiddenfalse. Execution ignores excess properties. Descriptions nonnormative; semantic schema exact.

## Output and formatting

Glob output array of {path:project-relative '/' path,type:'file'}; metadata {count:returned-length,truncated:boolean}.
Grep output array of {entry:{path:project-relative '/' path,type:'file'},line:positiveint,offset:nonnegativebyteoffset,text:string,submatches:[{text,start,end}]}; metadata {matches:returned-length,truncated:boolean}. Submatch positions UTF8 bytes within raw line; offset UTF8 bytes before line.
Glob content is ABS returned paths joined by LF, no finalLF. Emptyglob exactly No files found.
Grep content: 'Found N matches', then ABS_PATH+':', then '  Line LINE: TEXT', all joined LF; insert empty line before a changed path. TEXT retains original line ending, do not trim before join. Emptygrep exactly No matches found.
Both truncated contents append literal '\n\n(Results are truncated: showing first N results. Consider using a more specific path or pattern.)'. No extra footerotherwise. isErrorfalse. Preserve encounter order; no sort promised. Complete crossfile results compare full-row sets; single-filelineorder and truncationprefix exact.

Example UTF8 row:
```json
{"entry":{"path":"visible/a.rs","type":"file"},"line":2,"offset":5,"text":"Я needle\n","submatches":[{"text":"needle","start":3,"end":9}]}
```
Exact corresponding content as JSON string:
```json
"Found 1 matches\nABS_PROJECT/visible/a.rs:\n  Line 2: Я needle\n"
```

## Fixture

Initialize ONLY owned project with git init -q; .gitignore bytes 'ignored.txt\n'. No AGENTS.md. Write these UTF8 file contents (JSON strings):
```json
{"visible/a.rs":"head\nЯ needle\nNeedle\nliteral [x]\n","visible/b.txt":"needle\n","visible/.nested.rs":"needle\n",".secret.rs":"needle\n","ignored.txt":"needle\n",".git/search-probe.rs":"needle\n","options.txt":"--help\n"}
```
many/f000.txt…f104.txt each 'hitNNN\n'. lines.txt105 ordered lines hit000…hit104, each LF. long.txt 'needle'+2050 ASCIIx+LF. Snapshot fixture bytes/types aftersetup, including explicit .git probe; no subprocess reads of private agentDB. Default ignore rules apply because fixture is gitrepo.

## Eight groups —19 invocations

1. glob {pattern:'**/*.rs'} →visible/a.rs only; repeat hidden:true →also visible/.nested.rs and .secret.rs, never .git probe. Also glob {pattern:'no-such-*',path:'visible'} →empty success.
2. glob {pattern:'*.txt',path:'many'} →100 unique eligible f000…f104 files, truncatedtrue/defaultlimit. All105 eligible; validate returned subset/count, preserve actual encounter order.
3. grep {pattern:'needle',path:'visible/a.rs',caseSensitive:false} →lines2/3 ascending, original line text, exact byte offsets/submatches. line3 offset15, submatch Needle at0–6. Also grep {pattern:'__NO_MATCH__',path:'visible/a.rs',literal:true} →empty success.
4. grep literal [x] ina.rs (pattern:'[x]',literal:true) →line4 offset22, submatch start8/end11. Grep regex needle overroot →five files: visible/a.rs line2, visible/b.txt, visible/.nested.rs,.secret.rs,long.txt; exclude ignored.txt/.git. Grep {pattern:'needle',include:'*.txt',literal:true} →threefiles: visible/b.txt,ignored.txt,long.txt; positiveinclude overridesignore. Compare complete matching rows, not just filenames.
5. grep {pattern:'hit',path:'lines.txt'} →first100 lines/defaultlimit, truncatedtrue. Repeat limit1 →first1/truncatedtrue. Each line7bytes, offsets (line-1)*7, submatch hit at0–3. Exact samefileprefix.
6. grep needle inlong.txt →first2000 characters + '...' preview; submatch needle0–6, line1/offset0. Grep literal --help inoptions.txt →line1offset0/submatch0–6, option string remainsdata.
7. Errors: glob missing path '__missing_search_root__'→NOT_FOUND, message 'Search path does not exist: INPUT'; glob path:'options.txt'→NOT_DIRECTORY, message 'Search path is not a directory: INPUT'; grep pattern:'['→INVALID_PATTERN, message starts 'Invalid regex pattern:'; grep pattern:'needle',limit:0→INVALID_ARGUMENTS, message 'Invalid search arguments'. Native output{type:'error',code,message}, content=message,isErrortrue. Original compares corresponding rejection class, not diagnostic bytes. Preserve sameprocessNEXT_DONE aftereacherror.
8. Separate none-policy guard attempts both glob and grep (freshsessions); no advertisement/execution/result/content leak; sameSession nexttextNEXT_DONE. Entire fixture unchanged.

Missing/notdir glob pattern canbe '**/*'; invalidregex/defaultpath root; original source runtime excludes.git and honorshidden/ignore asabove. Every normal/recoverableerror call expects SEARCH_DONE second provider request. Root owns source Session/ROOTH comparison after nativeworks, explicitallow ownedfixture/toolcapabilitiestrue/steps2, disabledtitle+compaction. Same primitive toolnames/args; completed toolpart orerror then SEARCH_DONE. No raw filesystem API substitute. Root original PATH prepends dirname(ROOT_SEARCH_RG_BIN), samehash/pinned originalcommit. Fullcapturesprivate.
