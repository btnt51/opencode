# M4.04 public patch corpus v1.0.2

Enclose bodies below by `*** Begin Patch\n` and `\n*** End Patch` unless literal/wrapped input specified. Independent full-project reset before EVERY case and each runtime. Add uses `*** Add File: PATH` and `+TEXT`; Delete uses `*** Delete File: PATH`; Update `*** Update File: PATH`, optional `*** Move to: PATH`, `@@`, then -old/+new or space-prefixed context. No external mutation.

1. Two adds: new/deep/a.txt body +Я🙂 and new/empty.txt without body. Final Я🙂\n and empty bytes; parents created.
2. Mixed: initially edit.txt old\n, delete.txt gone\n. Add new.txt +added; update edit.txt old→new; delete delete.txt. Final added\n/new\n/absent; applied A/M/D.
3. Move: from.txt old\n; dest/new.txt prior\n. Update from.txt, move to dest/new.txt, old→new. Source absent/destination new\n; applied update at destination.
4. Repeated updates/dedup formatter: a.fmt one\n. Two Update hunks one→two then two→three. Upper runs once after both, final THREE\n. Two applied/files rows; diffs one→THREE then two→THREE.
5. Context selector: selector.txt section1\nold\nsection2\nold\n. `@@ section2`, -old/+new changes final old only.
6. EOF anchor: eof.txt same initial text; `@@`, -old/+new, `*** End of File` changes final occurrence only.
7. Fallbacks: four Update files exact.txt ` old\nold\n`→` old\nnew\n`; trailing.txt `old  \n`→`new\n`; indent.txt `  old \n`→`    new\n`; typography.txt `curly “x”\n`→`new\n`. Search old/old/old/curly "x"; replace new/new/four spaces+new/new. Exact matching beats earlier trim match.
8. Append-only append.txt initial head without LF; @@ then +tail. Final head\ntail\n.
9. Add overwrite overwrite.txt initial BOM+prior\n; Add +replacement. Final replacement\n without BOM, applied add/status added.
10. BOM/CRLF bom.txt BOM+a\r\nb\r\n; update a→A. Final BOM+A\nb\r\n, not edit's CRLF-preservation rule.
11. Literal wrapper: `"cat <<'PATCH'\r\n*** Begin Patch\r\n*** Environment ID: owned\r\n*** Add File: wrapper.txt\r\n+ok\r\n*** End Patch\r\nPATCH\r\n"`. Final wrapper.txt ok\n.
12. Literal not a patch. INVALID_PATCH, unchanged; message prefix patch verification failed:.
13. Begin/End only. EMPTY_PATCH, exact message patch rejected: empty patch.
14. Add first.txt +done then Update absent.txt old→new. PREPARATION_FAILED; first.txt absent, unchanged project.
15. keep.txt keep\n, target.txt original\n. Delete keep.txt then Update target.txt absent→changed. PREPARATION_FAILED, both unchanged.
16. Application partial: blocker regular file sentinel\n. Add first.txt +done then Add blocker/child.txt +blocked. APPLY_FAILED; first.txt done\n, blocker unchanged, child absent; no formatter calls. Message identifies failed blocker/child.txt and Completed before failure: first.txt; retain OS diagnostic differences.
17. Failed formatter partial mutation: a.partial BOM+old\n; update old→raw. Formatter writes PARTIAL\n without BOM/exit23. Tool success, actual PARTIAL\n but reported diff old→raw (pre-format text).
18. Malformed Add bad.txt followed by unprefixed bad. INVALID_PATCH, no files; prefix patch verification failed:.
19. None guard: force patch Add forbidden.txt +denied, no mutation/tool content leakage; initial PROVIDER_PROTOCOL then fresh text succeeds. Native-only, separate fresh DB/no formatter flag.

Formatter config map only .fmt upper and .partial partial. Each command [ABS_PYTHON,ABS_SCRIPT,MODE,"$FILE"], extensions matching respective suffix. Each environment FMT_LOG absolute; upper also FMT_VALUE FORMATTER_ENV. Inherited ALL commands FMT_LOG absolute/FMT_VALUE INHERITED. Script logs before action JSONL {mode,target:absolute,cwd:absolute,value:FMT_VALUE}. Upper reads UTF8/removes leading BOMs/normalizes CRLF to LF/uppercases/writes without BOM/exit0. Partial writes PARTIAL\n without BOM/exit23. Log empty per case/runtime; script/config readonly and outside project.

Updates produce final LF; BOM is separate from diff. Patch's failed formatter false result uses pre-format text for metadata even when bytes changed; no rollback. Prepare all before apply; apply sequentially; format only after all mutations. Public error codes in tester brief. Exactly twenty paired comparisons and native-only none guard; parser/context stable messages compared, OS detail retained separately. No permissions/sandbox/general config discovery claim.


20. Unicode-space matching. Initial unicode-space.txt JSON: "a\u00a0b\u2002c\u2003d\u2004e\u2005f\u2006g\u2007h\u2008i\u2009j\u200ak\u202fl\u205fm\u3000n\n". Update with @@, -a b c d e f g h i j k l m n, +normalized. Success: normalized\n; one modified file, additions1/deletions1; model content Success. Updated the following files: followed by LF M unicode-space.txt. This validates existing normalization; no prior defect assumed.
21. Post-apply reread failure. transient.txt initially a\n. Update @@ -a/+b, then Delete transient.txt in SAME complete patch. APPLY_FAILED, final transient.txt absent, no formatter calls. Exact message: Failed to read ABS_TRANSIENT_PATH: file does not exist. Completed before failure: transient.txt, transient.txt. Persist correlated error tool result, PATCH_DONE, then fresh same-session NEXT_DONE. Deduplicated non-delete applied targets are reread even when a later operation removed them.

Final corpus:21 Native attempts,20 paired Original cases; only case19 excluded from Original.
