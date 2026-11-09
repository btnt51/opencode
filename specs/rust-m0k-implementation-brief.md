# Implementation brief v1.2 — M0K CLI declarations

Task M0K, requirements M0K01–06, M0-R1/R8. Public companion
rust-m0k-public-contract.md normative for BOTH briefs. CLI runtime/errors and
full M0 remain open; M0L real-entrypoint qualification is IMMEDIATE NEXT.

M0K01 Generate rust/baseline.cli.json only from immutable
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and exactnineblob sourceprofile.
No application imports/network/config/credentials or handler execution.
M0K02 Enumerate45nodes/121expandedlocalparams/oneglobalflag. Preserve hierarchy,
aliases,positional/expansion order,constructors,optional/default/choice/cardinality,
hidden/description/schema and declared pairing-URLerror.
M0K03 Rootname build-dependent with opencode fallback. Pairtransform dynamic,
errorliteralrecoverable. Help/handlerfallbacks are NOT parserdefaults. Do notinfer
frameworkflags/inheritance/booleannegation/runtimeerrors/statuses.
M0K04 Exactsharedschema/order/CLIerrors,atomicwrites/deterministicbytes/pinprovenance.
Unsupportedrequiredsyntax fails ratherthanomitting declarations.
M0K05 Existingnineaccepted artifacts/generators unchanged (includes M0J),954IDs/
4773unresolved/M0J43/23 preserved. No RustCLI embedding/rebuild.
M0K06 Docsretain fullscope and immediateM0L. No reconstructedparser/emptyhandlers
mayqualify unchangedCLI behavior; normalentrypoint has pre-parseinitialization.

Technical: commands.ts uses Spec.make; ServerParams15consumers (includingdirect
models),PermissionParamsroot/run. RuntimeinstallsPrintLogs globally. Updater.methods
literalexport. UseexistingTypeScript+immutableGitpattern,no newframework.
Source references: firsttokenofdefiningexpression (Spec.make fornodes,
Flag/Argumentconstructor forparams,globalPrintLogsconstructor commands/commands.ts:7).
Expandedparamsretainsharedsource. NineGitblobIDsexact.

Own ONLY new rust/tools/generate-cli.ts,new rust/baseline.cli.json,narrow
rust/README.md in continuation. Coordinatorowns briefs/companion/ledger/status;
tester dedicatedtests/fixtures. You are not alone; preserveothers. No app/native/
client/existingartifact changes. Necessarystaticgeneration/syntax/type checks
allowed; root runsblackbox/broaderchecks. Return counts/hashes/actualchecks/freeze.

Acceptance: independentprojection/negativeCLI/canonical/invariance despite local
substitutions, oldhashpreservation, scopedstrict/lint, existingartifactchecks,
canonical Buncheck, finalreview againstpinnedsource. No runtimeparityclaim.

## Source and ordering precision — v1.0

For unresolved rows use the owning record source: root command Spec.make source
for name; pair.url parameter Flag constructor source for transform. Name keys
resolution,value,fallback; defaultkeys resolution,value; cardinalitykeys modifier,
min,max; transformkeys resolution,error; Sourcekeys path,line; Blobkeys path,blob;
Unresolvedkeys owner_id,field,reason,source. Literalnames have valueequal lastpath
segment. Rootdescription is a declaredstring ornull likeothercommands. Parameter
description text is preserved asdeclared, notinterpreted into defaultvalues.

## v1.2 settled child-order/source amendment

Commandkeys are now id,path,parent_id,name,aliases,children,description,params,source.
children:string[] holds direct-childIDs in declarationorder; leaves[]. Commands
arraystilllexical/rootfirst. Publicmatrix roworder restrictedtodirectchildren is
EXACT expectedchildorder forroot,debug,auth,mcp,plugin,session,service; everyother
nodeleaf. Thus44edges,7nonleaf,38leaves,eachnonrootreferencedonce underparent.
Aliasupdate doesnotcreateadditionalnode. All121param/modifiercounts unchanged.
GlobalPrintLogs correctsource:{"path":"packages/cli/src/commands/commands.ts","line":7};
oldruntime.ts:7 was incorrect. Unresolvedsource remainsowningrecordsource.
Matrixdoesnotlistordinarydescriptionstrings/allsourcepositions: omissiondoesNOT
implynull. Testerchecksprovidedprojection+remainingfieldshapes;reviewercompares
EVERY description/source/blob reference to immutableGit. Fullruntime/errors stays
open; M0L immediatelynext, preserveHOME/verifyOPENCODE_TEST_HOME+XDG+CWD isolation.

The companion now includes the fully expanded independent45-node/121-key
projection as a v1.2 clarification; counts/semantics/schema unchanged.

## Reconfirmed v1.2 public facts before affected rerun

No contractrevision. mini keyreplayLimit hasCLI name replay-limit;session/list
keymaxCount hasCLI name max-count. IDsusekeys,notexplicitCLIspellings. Whenpinned
Gitdataavailable butLOCALcheckoutfiles substituted, generate0/silent/identical
bytes: thisisimmutability,notinvalidpinneddeclaration. MissingGitdata is separate.
Prepared defaultartifactexists; default --check is a safe read-onlypositive probe.
