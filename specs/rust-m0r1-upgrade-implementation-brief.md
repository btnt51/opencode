# M0.21 implementation brief v1.0.3

UPGRADE01–06: finite pinned-source upgrade/update reference on owned installations. No production/helper changes expected. Capture-gated; independent tests/review required.

UPGRADE01 detection/nonmutation: compiled A at owned HOME/.opencode/bin/opencode; implicit-method upgrade v9.8.7 detects curl, skips current version, preserves bytes, zero requests. No public --dry-run option; version skip is not dry-run.
UPGRADE02 latest success: fresh A, upgrade, genuine pinned installer/controlled metadata/archive; installed bytes become verified B.
UPGRADE03 explicit/alias: fresh A separately for upgrade v9.8.8 --method curl and update v9.8.8 --method curl; equivalent semantic output/network sequence and B replacement.
UPGRADE04 installer endpoint503, A retained.
UPGRADE05 genuine installer invalid archive, A hash-identical/executable retained. Failure preservation, not generalized rollback after partial replacement.
UPGRADE06 evidence/isolation/cleanup across six cases.

Use existing compiled A9.8.7/B9.8.8 public manifest, exact pinned baseline. Serve baseline install bytes unchanged. Hardcoded HTTPS origins require owned no-forwarding CONNECT/TLS fixture for opencode.ai and registry.npmjs.org; ephemeral per-process trust only. Root has proved compiled CLI metadata fetch and real curl installer/archive traffic produce exact B with natural exits0 and owned-root cleanup. No fake installer/managerstub.

Critical isolation: copy binary to OWNED_HOME/.opencode/bin/opencode, set HOME=OPENCODE_TEST_HOME=OWNED_HOME. Genuine installer writes HOME. Never expose actual HOME to install command. No real DNS/global trust mutation.

Tester first owns narrow public network fixture in rust/e2e/tests/cli-upgrade/test_upgrade.py; root imports for captures. Final assertions wait for paired output/exit/transcript oracles. Same fresh tester completes one ordered unittest. No proxy framework. Root supplies opaque installer/archive/cert/key paths and hashes; tester never inspects fixture programs. Root owns runtime/docs/OS/publication/Git. Frozen TestMcpList provides roots/processrecording; no servicestart. CLI120s/fallback2s/workercleanup10s; preserve available timeout/HTTPpartial facts before assertion/nextaction, actual cleanup outcomes. Originals private/hash-bound. Reuse5parserhelpIDs;2parameterresidualsM0.29;whole/nativeM6.12 open. Explicitly reconcile unsupported dry-run wording in plan.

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
