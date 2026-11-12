# M4.03.a shared public corpus v1.0.1

Paths normalize dot/dotdot, relative against project. ABS_TARGET resolvedinput; RESOURCE project-relative forinternal, absoluteexternal, '/' separators. UTF8text, no finalLF in modelmessages. Existing BOM survives; repeated leading input BOMs collapsetoone. CRLF edit replacement adopts sourceCRLF, untouchedbytes unchanged. Typographyfallback maps smartquotes/dash/minus/spaces toASCII; exactfirst, thennormalized onlyifnoexact, thenWHOLE-LINE trailing-whitespaceignore (notindentation).

Successwrite output {operation:'write',target:ABS_TARGET,resource:RESOURCE,existed:boolean}; content 'Created file successfully: RESOURCE' or 'Wrote file successfully: RESOURCE'.
Successedit output {files:[{file:RESOURCE,patch:UNIFIED_PATCH,status:'modified',additions:number,deletions:number}],replacements:number}; metadata.files ==output.files. Content 'Edited RESOURCE (1 replacement)' or 'Edited RESOURCE (N replacements)'. Patchgenericunified4contextlines, finalLF, linecounts excludingcontext/markers, source-compatiblefields.
Errors output{type:'error',code,message},content=message,isErrortrue. OtheroutputsisErrorfalse.

##20 independent calls

Use knownfixture path cases/target.txt for ordinaryoverwrite/edit unlessspecified; deriveactualresolvedpaths and recordcomplete resetrecipe. Ownedexternal target project.parent/outside/target.txt. Root mayreset projectcontents+ownedoutside only, neverDB/artifacts. All .txt/noformatter. Manifest mustrecordliteralchosenpaths andrecipes soRootcannotguessinitialstate.

1 write new/deep/hello.txt content 'Я🙂\n', absentparents→exactUTF8/parents,existedfalse.
2 write empty.txt content'' before'old\n'→zero bytes/existedtrue.
3 write bom.txt content'\uFEFF\uFEFFnew\n' beforeBOM+'old\n'→oneBOM+'new\n'.
4 write parent/child.txt content'new'; parentregularfile'sentinel'→IO_ERROR/unchanged.
5 write absoluteownedexternal.txt content'outside\n',absent→exactbytes/absoluteRESOURCE.
6 write directorypath cases/directory→IO_ERROR/unchanged.
7 edit before'Я🙂 old\n',old'old',new'new'→'Я🙂 new\n',1replacement.
8 edit before'aaaa\n',old'aa',new'b',replaceAlltrue→'bb\n',2nonoverlapping.
9 edit before'same\nsame\n',old'same',new'new'→MULTIPLE_MATCHES unchanged.
10 edit before'keep\n',old'absent',new'new'→NO_MATCH unchanged.
11 edit absent cases/missing.txt old'old',new'new'→NOT_FOUND/notcreated.
12 edit before'keep\n',old/new both'keep'→NO_CHANGES unchanged.
13 edit existing before'keep\n',old'',new'new'→EMPTY_OLD_STRING unchanged.
14 edit beforeBOM+'one\r\ntwo\r\n',old'one\ntwo',new'Я\nend'→BOM+'Я\r\nend\r\n',1.
15 edit before'curly “quotes”\nminus − one\nspace\u00A0here\n',old'curly "quotes"\nminus - one\nspace here',new'normalized'→'normalized\n',1.
16 edit before'exact - match\nexact − match\n',old'exact - match',new'selected'→'selected\nexact − match\n',1(exactpriority).
17 edit before'a  \na  \na  \n',old'a\na',new'x',replaceAlltrue→'x\na  \n',1nonoverlapfallback.
18 edit before'old\n'+keep01…keep10(eachLF)+'old'(nofinalLF),old'old',new'new',replaceAlltrue→bothchanged/no finalLF/2/two diffhunks.
19 nonepolicyforcedwrite→nomutation/resultleak;freshNEXT_DONE.
20 nonepolicyforcededit→nomutation/resultleak;freshNEXT_DONE.

Case4/6 exactIO_ERROR message 'Unable to write INPUT'.
NO_CHANGES 'No changes to apply: oldString and newString are identical.'
EMPTY_OLD_STRING 'oldString must not be empty. Use write to create or overwrite a file.'
NOT_FOUND 'File not found: INPUT'
NO_MATCH 'Could not find oldString in INPUT. It must match exactly, including whitespace and indentation.'
MULTIPLE_MATCHES 'Found 2 matches for oldString, but expected exactly one. Add more surrounding context to make oldString unique, or set replaceAll to true to replace every occurrence.'

## Diff example before aLF after bLF, resource cases/edit.txt
```diff
Index: cases/edit.txt
===================================================================
--- cases/edit.txt
+++ cases/edit.txt
@@ -1,1 +1,1 @@
-a
+b
```
PatchendsLF. Add literal '\ No newline at end of file' afteraffectedlineswithoutLF. Case18 hunkranges1–5 and8–12; fourunchangedcontextlinesadjacenttoendpointchanges. Semanticapplymustyieldexactafterbytes; rootcomparesactualsourcepatches, no silentnormalization.

Original18ordinarycalls use exactNativeinputs/resetrecipes; twoNative-noneguardsarenotclaimedasoriginalpermissionparity. Bothsides mutationafterbytes and unaffectedcompletefixturestate required. Sourceformatterenabledbehavior deferredexplicitlyM4.03.bNEXT; LSP/snapshot/undo/watcher edits sourceTODO, notinventedhere. Crash-replay idempotency notestablishedbysyntheticauthorizedmutations.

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
