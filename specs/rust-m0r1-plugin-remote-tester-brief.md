# PUBLIC TESTER BRIEF — M0.26 v1.0.0

Validate genuine saved remote-plugin observations under **REMOTE01–06**. Return plan first; author one runnable stdlib unittest. Root runs it. Own only `rust/e2e/tests/cli-plugin-remote/test_plugin_remote.py`. Do not inspect application, transport or fixture implementation source.

**REMOTE01:** verify supplied accepted bindings; do not replay accepted36 cases or M0.25. Parameter breadth/native/platform scope stays open.

**REMOTE02:** verify frozen public fixture and transport attestations for two isolated profiles:

- R: npm registry, target `m0r1-remote-plugin@^1.0.0`; versions1.0.0→1.1.0.
- G: HTTP Git, target `git+http://127.0.0.1:GIT_PORT/plugin.git#moving`; genuine manifest-bound commitsA→B.

Actual port substitutions are supplied before capture. Require initially empty installation/cache, real initial metadata/tarball or Git-object fetch, installed bytes matching opaque frozen inputs, and no external requests. Dependency-free fixtures and unrelated sentinel are supplied as opaque bytes with hashes/modes.

**REMOTE03:** exactly20 target captures, ordered as annex. Compare literal argv, profile/phase and all exact published stream/exit oracles. Never retry a captured command. Omitted targets and explicit targets remain distinct.

**REMOTE04:** verify independently supplied expected configuration, installed package bytes/version, setup marker and active inventory after each relevant phase. Checks leave installed A unchanged despite available B. Update installs B; configured target stays unchanged. Failure preserves declared last-success state according to the finalized public oracle. Removal removes only the selected entry; sentinel survives every checkpoint; repeat removal leaves configuration unchanged. Do not infer inventory removal before the declared reload/activation boundary.

Public readiness operations use authenticated GET `/api/integration` then `/api/plugin` with:

```python
urllib.parse.urlencode({"location[directory]": "/sandbox/cwd"})
```

Basic username `opencode`, password `mcp-list-test-password`. Required envelope: `{location:{directory:"/sandbox/cwd",...},data:[...]}`. Plugin entries use `id`, nested `source.type/target/version`, `features.server`, `state.status`. Require active builtin plan plus the expected active remote fixture. Extras allowed. One90s budget, requests≤30s/remaining; only complete valid-unready pairs may retry.

**REMOTE05:** validate complete operation chronology, protocol receipts, snapshot continuity, natural CLI bounds180s and genuine source lifecycle. Failed/incomplete body reads retain known headers/status/received bytes/error/timing. Full private diagnostics remain hash-bound; public assertion failures expose case/predicate/hash/length only. Validate independent host-generation cleanup audit and all declared paths/listeners.

Use acyclic report→audit payload binding specified below. No runtime transport is implemented in this test.

**REMOTE06:** exactly one discovered unittest with meaningful negatives for missing remote fetch, wrong version/ref, install during check, incorrect selection/order, changed sentinel, hidden failure, failed cleanup and incorrect bindings. Recompute non-target hashes for semantic negatives.

Inputs:

```text
ROOT_PLUGIN_REMOTE_REPORT_PATH
ROOT_PLUGIN_REMOTE_BINDINGS_PATH
ROOT_PLUGIN_REMOTE_FIXTURE_PATH
ROOT_PLUGIN_REMOTE_ORACLES_PATH
```

Missing inputs fail. Root runs from `C/rust/e2e`:

```text
python3 -m unittest discover -s tests/cli-plugin-remote -p test_plugin_remote.py
```

Final stream/error oracles and opaque fixture manifest are prerequisites to assertion-writing GO.

# PUBLIC TESTER amendment — M0.26 v1.0.1 (transport superseded by v1.0.2 below)

После `plugin remove TARGET` (09):

1. authenticated `POST /api/location/reload` с encoded query `location[directory]=/sandbox/cwd`, без тела →204;
2. GET integration→plugin readiness;
3. require active plan и sentinel, remote plugin отсутствует;
4. выполнить10 repeat remove; configuration bytes должны остаться неизменными.

Sentinel: opaque accepted local J, ID `fixture.javascript`, fixture directory `/sandbox/fixtures/j`, exact manifest-bound server path и marker. Его source/config/marker сохраняются; не исполнять и не анализировать fixture source в replay validator.

Installed `version` означает resolved version: registry1.0.0/1.1.0 либо полный Git commit. `package_version` — отдельное значение из package.json; для Git оно не обязано совпадать с commit.

Протокольные/installed/snapshot schemas ниже нормативны. Root публикует их вместе с inputs; final stream assertions ждут capture-oracle amendment.

# Дополнение к ОБОИМ briefs — M0.26 v1.0.2

Git transport возвращается к настоящему HTTP-served bare repository. Нормативные targets:

```text
R = m0r1-remote-plugin@^1.0.0
registry = http://127.0.0.1:49376/

G = git+http://127.0.0.1:49377/plugin.git#moving
missing G = git+http://127.0.0.1:49377/missing.git#moving
```

Root обслуживает real bare Git repository через HTTP после `git update-server-info`; после движения `moving` A→B обновляет опубликованные server-info файлы. Первоначальные Git-object GETs и установленный commit/точные package bytes совместно доказывают настоящий remote fetch. Один запущенный HTTP server этого не доказывает.

Для обоих endpoints `TransportRequest.protocol:"http"`; actual method/path/raw query/status, response length/hash, completeness/error обязательны. Git-daemon вариант, `git-upload-pack` method и `status:null` не используются.

Failure phases: registry resolution requests →503; HTTP Git requests →503; объявленные missing resources →404. Все фактические запросы сохраняются, без заранее выдуманной точной кратности.

Сохраняются standalone schema v1.0.1, различие resolved `version`/`package_version`, private `.npmrc`, Git environment, removal reload/readiness recipe и20 captures. `Report.contract_version:"1.0.2"`.

Scratch Git clone допустим отдельно в preparation namespace/cache и не заменяет доказательство fetch во время target capture. Root замораживает fixture archive до приложений. Дальнейших переключений протокола без фактического capability failure не требуется. Production writes NONE.

# PUBLIC TESTER oracle amendment — M0.26 v1.0.2

Для R01–R10 и G01–G10 проверять точные stream descriptors и independently frozen semantic expectations из Oracles. Для06/07 одновременно обязательны реальные503 observations, natural exit0/empty stderr, exact currentB/No plugin updates available stdout и неизменные installedB/config/sentinel. Не требовать ошибочный CLI exit при этих503. Для08: real missing404, exit1, empty stdout, exact private-stderr descriptor.
09: POST reload204 и полный inventory readback activeplan/J, remoteabsent. После09/10 installed cacheB и markerB остаются; после10 config byte-identical после09.
Все transport records сохраняются. Только явно перечисленные healthy Git404 разрешены; каждый404 не является ошибкой target. Initial install требует metadata/tarball или Git-object transfer плюс installed-byte/version corroboration.
Private stdout/stderr descriptor не открывать; namespace FileRecord paths не являются host paths для чтения. Report complete не означает independent app replay/native parity.

# Уточнение к ОБОИМ briefs — M0.26 v1.0.2, REMOTE04

Сохранять archive member mode `0644` как самостоятельный integrity invariant. Для обычных non-executable файлов этого corpus ожидаемый installed mode вычисляется независимо:

```text
expected_installed_mode = archive_member_mode & ~namespace_umask & 0777
0644 & ~0077 = 0600
```

`namespace_umask=0077` должен иметь отдельное runtime/environment attestation; нельзя выводить его из observed installed mode. Bytes и SHA256 остаются точными. Marker проверяется отдельно по объявленному mode `0600`.
Правило не распространяется автоматически на directories, executable files или файлы с явной последующей сменой permissions. Фактические modes сохраняются без исправления; несоответствие ожидаемой проекции остаётся failure.
После capture Root добавляет bound umask attestation и эту permission projection в публичный oracle. Scope,20 targets и artifact version не меняются.

# Единое PUBLIC уточнение к ОБОИМ briefs — M0.26 v1.0.2

1. Initial installation: initial_snapshot.installed содержит ровно одну запись выбранного target: `{target:TARGET,version:null,package_version:null,active_generation_path:null,files:[]}`. Это отсутствие установки, не требовать installed:[]; перед01 запись совпадает с initial.
2. 81transport/42HTTP/1180paths — фактические counts, не general constants; uniqueIDs/links/auditcoverage доказывают полноту. exact_request_count_required:false; дополнительные actual installer requests сохраняются.
3. Initial metadata/tarball/Gitobject GET требуют status200, exactbytes/hash и capture binding; один nonempty body не доказывает успешныйfetch.
4. remote_absent проверяется среди всех inventory entries по target/plugin identity, включая inactive/failed. Plan и sentinel одновременно active с requiredsourcefields.
5. Semantic negative install-during-check заменяет existingA на coherentfixtureB после02/03, сохраняя одинtarget и validshape. Appendingmalformedsecondrecord проверяет другойguard.
6. Mandatory host generations independent; namespaceidentity capturebinding отдельно. DirectR samples nonempty/bound/0077; G inheritedcommonlauncher без directsample.
Остальные snapshotcontinuity/configtemplates/streamdescriptors согласованы; scope20captures/frozenoracles не меняются.

# PUBLIC validator clarification — BOTH M0.26 briefs v1.0.2

Use one test-owned entry point, for example `validate_model(report,bindings,fixture,oracles,audit)->None`, raising private-safe validation failure. Positive replay and every semantic negative invoke the same validator, not separate simplified predicates. Mutations preserve unrelated schema, mirroredcapture/opresults and recomputed non-targethashes.

- Transport: initialGit proof GET/status200/nonemptyBODY and exactfrozenobjectbytes/hash. Eachrequest checked against fixture.routes/opaqueGitfilemap/phase: healthyexisting200,unavailable503,missing404; optionalhealthy404onlylisted (noneactual).
- Transitions: declaredbefore/afterfields and placement publication/ref02→03,failure05→06,restore08→09. GrefA→B; don'twhole-dict-equalunrelatedtransitionkinds.
- Readiness: consecutiveorderedcompletepairs, shared90swallbudget, request≤30/remaining, stopfirstjointready. Capture→reload204where09→readiness→nextcapture chronology; snapshotinventoryref isthatcheckpoint's finalreadypluginGET.
- Privacy: failurescase/predicate/hash/lengthonly; no operanddiffsrawstreams/config/protocol/privateDescriptors.

Oneboundedtest-ownedrefactor; artifacts/20captures/oracles/versionunchanged, noapplicationrerun.

# PUBLIC clarification — existing REMOTE02/04/05/06

Wrong-version/ref negatives preserve selectedR04/G04 BEFORE and all earlier checkpoints. Change selectedAFTER installation to wrongversion/ref and propagate coherentlaterbefore/after/mirroredrecords asneeded, recomputingnon-targethashes. Reachversion/refguard without firstbreaking03.after→04.before continuity.

InitialR01 metadata ANDtarball proof eachrequires actualGET,status200 andexactexpectedbytes/hash.
Artifacts/version20captures/runtime unchanged.
