# Implementation brief v1.5 — M1G

CI integration addendum (M1G-03, same public behavior): include the new M0B
generator --check and test_m0b_baseline in the readiness lane, alongside all
previous suites. Include rust-m1h-node-capture.test.ts with the TUI proof.
Typecheck all four new M0B tools/workers, and the test-owned capture helper in
a strict Node/Bun-only environment without DOM globals. Use existing type roots,
no new dependencies or copied test implementations. Preserve 60s TUI timeout,
absolute Bun path, frozen install and actual log collection. Remote CI remains
unexecuted unless separately observed. Owner remains workflow/toolchain/bootstrap
only; do not modify other producer/test paths to satisfy a check.

Analyst publicoperationaddition: visibleCommands doesnotprove searchinputfocus.
WaitCommands AND app.renderer.currentFocusedRenderable instanceof public
InputRenderable (@opentui/core), then typeText and verify focusedinput.value
exactlyM1probe beforefilteredentry/Enter. Use publicrenderpolling+asyncyields.
No directvalueassignment/fixturechanges; allpriorassertions retained.

Analyst publicoperationaddendum: afterCtrlP waitvisible Commands dialog BEFORE
typing, then waitfilteredcommandTITLErow distinctfooter/searchquery (e.g.F6
shortcut), thenEnter; requiredialogclosedandexactM1probe2. Existingfootertext
isNOTpaletteentryproof. Preservevalidfixture. Archiveoldinvalidfixture byrename
tui.tsx -> tui.tsx.invalid preservingbytes/SHA, outsideTSsourceextensions; mark
invalid/notqualified. No productconfigexclusions orcontentchanges.

Analyst replacement M1G-01 operation: preserve validfixture3515... unchanged.
Binding remainsf6; mockspecialkey pressKey("F6") uppercase. Isolate state:
temporary.path. ready=terminalhandoff only: poll public renderOnce/capture up to
30s wallclock until loading/finishing-startup absent AND exactM1probe0visible.
No skipInitialLoading/no removedassertions/fixtureedits. Testtimeout60000 (CItoo).
AlwaysawaitappasyncDispose in finally beforetempdeletion, includingfailure.
All keyboard/palette/counter0->1->2 and exactly-oncecleanupassertions retained.

Analyst replacement M1G-01 preconditions: discoverable tui.tsx DEFAULT-exports
Plugin.define. Keymaplayer belongs to a mountedcomponent: register it inside
app-slot render, returnnull; separate home.footer.status displays sharedcounter.
Use public fixture in rust-m1g-public-fixture.md at fixture/m1g/valid/tui.tsx.
Preserve old named-export fixture unchanged as INVALID/notqualified, not a product
compatibility failure. Newvalid source frozenbeforequalification, package target
validDIRECTORY. Input helperpressKey modifiers object {ctrl:true}, notarray.
Other requirements/ownership unchanged. No TUIproduction changes justified.

Remaining M1 readiness evidence, not full Rust embedding/Workerd parity.

M1G-01 TUI proof: frozen unchanged public @opencode/plugin/tui plugin in real
production app/OpenTUIrenderer; home.footer.status reactive counter, globalF6
command/palette, awaited cleanup. Width44/100, keyboard/palette, exactly-once
cleanup. No mocked Plugin Context/visualcopy. Existing test/fixture/app.ts harness;
plugin package target DIRECTORY containing tui.tsx. Config plugins:[{package:ABS,
options:{marker:ABS}}]. No TUIproduction writes absent observeddefect.

M1G-02 Add rust/tools/bootstrap.ts CLI `bun run rust/tools/bootstrap.ts [--check]
[--root ABS_ROOT]`, defaultroot fromscript. Provision5 ordinary relocatablelinks:
rust/e2e/fixtures/node_modules/effect -> packages/sdk/node_modules/effect;
m1d,m1e,m1f fixturelocal @opencode-ai/plugin -> rust/legacy-plugin;
rust/legacy-plugin/node_modules/zod -> packages/plugin/node_modules/zod.
Preflight ALLtargetdirectories/conflicts beforechanges. Missingprerequisite or
conflictingexistingentry exit1, concisenonempty stderr, NOchanges. Neverreplace
unrelatedentries. Matchinglinks idempotent. Check writesnothing, failsmissingwrong.
Success JSON {ok:true,changed:N}, numbercreated; checksuccess0. Unknown/duplicate/
missingargs/relativeroot -> exit2/emptystdout. No network/install/secrets.

M1G-03 Pin rust/rust-toolchain.toml Rust1.85.1 +rustfmt/clippy, retain MSRV1.85/
Cargo.lock. Add .github/workflows/rust.yml LinuxCI using existing pinnedcheckout/
setupBun actions, Bun1.4.2 frozeninstall, bootstrap/check, Cargolockedfetch then
offlinefmt/check/clippy/test/release, host/package typechecks, inventorycheck,
rootBuncheck, allbridge suites andTUIproof. Tests frompackage/rustdirs. Bounded
sufficient jobtimeout, retain logs. No modelcredentials/providers. Configuration/
localequivalent checks do NOTprove remoterun.

M1G-04 Coordinator ADR: nativeRustlibrary+CABI/NodeAPIcallback architecture and
WorkerdWasm/hostcapabilities; retainTShost until namedM6prototypes pass. Audit
existingdomain evidence/runtime/distribution/naming/M0behaviorbenchmark gaps.
No inventedperformance/silentM0scope reduction.

M1G-05 Implementer owns bootstrap.ts, rust-toolchain.toml, rust.yml ONLY, nottests/
docs. Tester owns packages/tui/test/rust-m1g-plugin.test.tsx,
packages/tui/test/fixture/m1g/**, rust/e2e/test_m1g_bootstrap.py. Coordinator docs.
Notalone preserveedits. Newfocusedtests/relevantTUIregression/fullbridge,
canonicalcheck/typechecks/review. No newdeps.
