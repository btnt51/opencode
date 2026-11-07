# Public tester brief v1.5 — M1G

CI audit addendum (M1G-03): coordinator/reviewer verify readiness wiring for
M0B generator/check and its public CLI tests, M1H capture regression, all new
tool typechecks and Node-only helper typecheck. No change to your public TUI or
bootstrap scenarios; do not read workflow or derive expected behavior from it.

Analyst publicoperationaddition: import {InputRenderable} from "@opentui/core".
VisibleCommands doesnotprove searchinputfocus. WaitCommands AND
app.renderer.currentFocusedRenderable instanceof InputRenderable, then typeText
andverify focusedinput's PUBLIC value==="M1 probe" BEFOREfilteredentry/Enter.
Use boundedpublicrenderpolling+shortasyncyields. No assigningvalue/fixturechanges.
Alloriginal counter2/keyboard/palette/disposeassertions retained. This is public
render API observation, not production source/introspection.

Analyst publicoperationaddendum: afterCtrlP waitvisible Commands dialog BEFORE
typing, then waitfilteredcommandTITLErow distinctfooter/searchquery (e.g.F6
shortcut), thenEnter; requiredialogclosedandexactM1probe2. Existingfootertext
isNOTpaletteentryproof. Preservevalidfixture. Archiveoldinvalidfixture byrename
tui.tsx -> tui.tsx.invalid preservingbytes/SHA, outsideTSsourceextensions; mark
invalid/notqualified. No productconfigexclusions orcontentchanges.

Analyst replacement M1G-01 operations: preservevalidfixture3515... unchanged.
createAppFixture({width,state:temporary.path,config:...}). pressKey("F6") sends
functionkey, lowercaseliteral doesnot; fixture bind:"f6" unchanged. CtrlP
pressKey("p",{ctrl:true}). ready=terminalhandoff only. Beforeinput, public
renderOnce/captureCharFrame +shortawaiteddelays <=30s wallclock until startup
Loadingplugins/Finishingstartup absent AND exactM1probe0visible; keepassertion0.
waitForFrame options {maxPasses?:number}, NOTtimeoutMs; defaultpasses notwalltime.
Run bun test ./test/rust-m1g-plugin.test.tsx --timeout 60000. Alwaysawait
app[Symbol.asyncDispose]() in FINALLY, evenfailure, beforetemp/source deletion.
No frozenfixturechanges/skippedloading/removedlayout-or-counterassertions.

Analyst replacement M1G-01: tui.tsx must DEFAULT-export Plugin.define. Reactive
keymaplayer registered inside mounted app-slot renderer, separate footer slot.
Preserve oldfixture/m1g/tui.tsx bytes as invalidprecondition/notqualified. Create
EXACT publicsource specs/rust-m1g-public-fixture.md at fixture/m1g/valid/tui.tsx,
reportSHA/waitfreeze BEFOREqualification, target validDIRECTORY. Publichelper
pressKey(key:string,modifiers?:{shift?:boolean,ctrl?:boolean,meta?:boolean,
super?:boolean,hyper?:boolean}):void. F6=pressKey("f6"); CtrlP=pressKey("p",
{ctrl:true}); awaittypeText("M1 probe"), pressEnter. Width44/100 counter0->1->2,
markerabsentbeforeawaiteddispose, exactlydisposed\n after. No casts/sourcechanges
toaccommodateruntime. Other v1 requirements unchanged; oldnamedexport notproof.

Freshcontext/publicinterfaces ONLY. Return planFIRST. Own
packages/tui/test/rust-m1g-plugin.test.tsx, packages/tui/test/fixture/m1g/**,
rust/e2e/test_m1g_bootstrap.py. No production/dependencyreads, providers/secrets.
Notalone preserveothers.

M1G-01 Public Plugin import from @opencode/plugin/tui, createSignal from solid-js,
appendFile from node:fs/promises. Plugin.define({id,setup(context)}) returns
definition; setup returns sync/asynccleanup. context.ui.slot({append:
"home.footer.status",render:()=> <text>…</text>}); context.keymap.layer(()=>
({mode:"global",commands:[{id:"m1.probe",title:"M1 probe",bind:"f6",palette:true,
run:()=>…}]})). Freeze fixture/m1g/tui.tsx beforequalification. Counter0, command
increments1, renderedtext "M1 probe N". Cleanup waits25ms then appends disposed\n
to String(context.options.marker). No casts/sourceaccommodation.

Approved TESThelpers: createAppFixture from ./fixture/app accepts {width,height?,
state,config,fetch?}; tmpdir from ./fixture/fixture returns asyncdisposable {path}.
Configure {animations:false,plugins:[{package:ABS_FIXTURE_DIRECTORY,
options:{marker:ABS_FILE}}]}. App exposes ready, waitForFrame(predicate),
captureCharFrame(), renderOnce(), mockInput.pressKey(name,modifiers?),
mockInput.typeText, mockInput.pressEnter, awaited [Symbol.asyncDispose](). Keep
sources/workdir untildisposal. Width44/100 initial0, F6->1, Ctrl-P paletteentry
"M1 probe", selecting->2. Marker absentbeforedispose, exactly disposed\n after
awaiteddispose. RetainedTUI proof, NOTRustserverintegration.

M1G-02 Public bootstrapCLI `bun run rust/tools/bootstrap.ts [--check]
[--root ABS_ROOT]`. Isolatedrootprereqs directories packages/sdk/node_modules/effect,
packages/plugin/node_modules/zod, rust/legacy-plugin. Normal creates5resolvable
links: rust/e2e/fixtures/node_modules/effect; m1d/m1e/m1f local @opencode-ai/plugin;
legacy-plugin zod. First {ok:true,changed:5}, repeat changed0. Relocateentiretree:
linksresolve. Checksuccess0/no writes; missing/wronglink exit1/nochanges. Missing
prereq/conflictingregularfile-or-link exit1/no replacement/partialprovisioning.
Unknown/duplicate/missingargs/relativeroot exit2/emptystdout. Failurestderrnonempty.
No installation/network.

M1G-03/04 Coordinator/reviewer auditCI/ADRs. No inferred remoteCI/nativeembedding/
Workerd/performance qualification. Do not inspectproduction/workflow to derive
tests.

M1G-05 From packages/tui: `bun test ./test/rust-m1g-plugin.test.tsx --timeout 30000`.
From rust supplied OPENCODE_BUN: `PYTHONPATH=e2e python3 -m unittest test_m1g_bootstrap`.
Wait coordinatorbootstrapready forqualification, reportfixtureSHA beforefreeze.
Public renderer mayneedloopbackpermission/installednativeartifacts. Preserveoldtests.
