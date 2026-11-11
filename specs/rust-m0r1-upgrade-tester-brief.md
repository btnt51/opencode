# M0.21 tester brief v1.0.3

UPGRADE01–06: one ordered unittest, six upgrade calls. PLAN first; initial ownership network fixture only. Final assertions wait for capture amendment. Own only rust/e2e/tests/cli-upgrade/test_upgrade.py; no production/helper inspection or applicationexecution.

Verify public artifacts specs/fixtures/rust-m0r1-root-tui-c/artifacts.json in supplied C root. A/B public --version: opencode v9.8.7+LF / opencode v9.8.8+LF. Supplied ROOT_UPGRADE_INPUTS_JSON_PATH manifest gives opaque installer/archive/certificate/private_key fixture paths/sha256/bytes. Read opaque payload bytes only, verify hashes, serve unchanged; no fakeinstaller.

Approved companions: specs/rust-m0r1-source-runtime.md and specs/rust-m0r1-session-delete-tester-brief.md(helper operations only). Exact composition: inner.setUp(); profile_roots={"empty":inner.root/"project"}; bootstrap=profile_roots["empty"]; configure/install once. Register cleanup immediately. Preserve inherited evidence+upgrade. Processcwd=bootstrap.

For EACH case fresh owned HOME; copy A to HOME/.opencode/bin/opencode/executable. Absolute direct binary command. HOME=OPENCODE_TEST_HOME=ownedHOME, owned XDG/temp roots, PATH starts ownedbin, SHELL=/bin/bash. Clear GITHUB_ACTIONS/GITHUB_PATH/VERSION/ambientcredentials/proxies. Never actualHOME. Per-process HTTPS_PROXY/https_proxy=ownedproxy; NO_PROXY/no_proxy empty. NODE_EXTRA_CA_CERTS/CURL_CA_BUNDLE=suppliedephemeralCA. TLS verification enabled, no systemtrust/DNS changes.

1 upgrade v9.8.7: implicitcurl detected, skip/currentversion, zero requests, unchangedA.
2 upgrade: latest9.8.8, exactB.
3 upgrade v9.8.8 --method curl: exactB.
4 update v9.8.8 --method curl: equivalentto3.
5 sameexplicitupgrade, installerGET503: failure/exactA.
6 sameexplicitupgrade, invalidarchive: failure/exactA.

Verify destination SHA and --version after each. Preserve config/sentinel/shellbytes. Record authorized shimcreation on success. No generalizedrollback or dryrun claim: no --dry-run exists. Exactoutputs/exits/networkcounts pendingcapture.

Initial fixture interface: UpgradeFixture(certfile,keyfile,installer_path,archive_path); start(); proxy_url; set_case(name,mode); snapshot(); stop(timeout=10). Modes success/installer503/invalid_archive. Capture CONNECT authority and HTTP method/path/status/bytecounts/milestones. Reject unknown authorities/resources, NEVER forward upstream. Exact Content-Length/close responses/no redirects. Workers bounded10s. Save facts before nextaction; independently cleanup aftererrors, retain actualresults. Root executesapplications; ASTonly.

Use approved _run timeout120s; record actualstart/reap/exit/signal/timeout/streams/timing. Save EVERY operation before assertions/nextaction. Preserve all available timeoutpartials before furtheractions; fallback2s. Whole inherited evidence+upgrade at ROOT_TUI_ARTIFACT_DIR/upgrade-public-evidence.json. Root runscaptures/tests/checks/OS/review, originalsprivate/hash-bound. Reuse5parserhelpIDs;target/method residualsM0.29;whole/nativeM6.12 open.

## Final contract v1.0.2

Normative public companion specs/rust-m0r1-upgrade-public-oracles.json v1.0.2 settles all six exact argv, natural exits, empty stderr, installed SHA/version, shim and HTTP method/path/status/bytecount/authority expectations. SAME0/A; LATEST0/B; EXPLICIT0/B; ALIAS0/B; DOWNLOAD_FAILURE1/A; INSTALL_FAILURE1/A. LATEST metadata twice; other non-skip cases once; failure paths stop at installer503 or invalid20bytearchive as specified. No timeout/signal/fallback.

Normalize in EXACT order: remove ONLY raw spinner-frame text matching
`(?:(?<=\n)|(?<=\x1b\[J))[◒◐◓◑]  Upgrading\.{0,3}(?=\x1b\[999D\x1b\[J)`;
then remove ANSI CSI `\x1b\[[0-?]*[ -/]*[@-~]`;
compare entire remaining stdout exactly. Frames are cursor-updated, not newline-separated. Preserve all other characters/order; no broad whitespace/progress/diagnostic filtering. EXPLICIT/ALIAS full normalized stdout and HTTP sequences equal.

Success creates regular opencode2 shim SHA256 cd03022601e4848a957999a2a7b1c1ccf18b94f9a084a44719f62abaacebe83c. Skip/failures have none. Config/sentinel/shell original bytes unchanged.

Validate association of CONNECT authority, matching HTTP Host and resource: opencode.ai:443 only metadata/installer; registry.npmjs.org:443 only probe/archive. Record/reject mismatches/unexpected requests; they fail acceptance, never forwarded.

CA/certificate/key ephemeral hashes are verified from current supplied runtime manifest, not permanently embedded in test source. Rotation requires no source change. Installer/archive fixed payload pins remain verified. No new scenarios/framework/production changes.

## Existing operation corrections v1.0.3

Use actual helper attributes BEFORE configuring/installing:
```
inner.profile_roots = {"empty": inner.root / "project"}
inner.bootstrap = inner.profile_roots["empty"]
inner._configure_environment()
inner._install_runtime()
```
Local variables do not configure helper. Require installed bootstrap exists before preflight; no argv/runtime workaround. Register independentcleanup immediately. Wrap inner.doCleanups to record actualreturn/error and save WHOLE inheritedobject+upgrade AFTERhelpercleanup. Independentlycontinuecleanup/save aftererrors; evidencewritefailure mustnot skipcleanup/maskoriginalfailure.

Save actual BEFORE/AFTERobservations BEFOREassertions: binarypath/size/filetype/SHA256+versionresult; shimabsence oractualtype/regular/nonsymlink/hash; sentinel/config/shell actualbytes orprivatebyteartifacts path/length/hash. Never fillobservedfieldsfromoracles. Resolving symlink isnotregularshim.

Everyprocess requires actual process_started/reaped/expectedexit/nosignal/notimeout/nofallback/elapsedbound; reuseapproved_run. Validownedconfig {}+LF is sufficient; no themespecificfixture. PreserveR1 as setup/launchfailure beforeANYapplication/upgradecase. Sixcases/oracles unchanged.
