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
