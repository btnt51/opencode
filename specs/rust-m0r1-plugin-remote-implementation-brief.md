# IMPLEMENTATION BRIEF — M0.26 v1.0.0

**Task:** remaining remote plugin source-reference qualification. Production writes **NONE**. Root owns temporary operators, fixtures, captures, namespace transport, independent audit, publication and Git. Fresh tester owns only `C/rust/e2e/tests/cli-plugin-remote/test_plugin_remote.py`; artifact replay, plan first, AST-only execution by tester.

**REMOTE01 — reuse/accounting.** Reuse accepted plugin v1.4’s36 settled cases and M0.25 cold qualification without replay. New scope is four remote handler residuals add/check/update/remove and `profile:plugin-remote`. Preserve three parameter residual IDs under M0.29 with `original_owner:M0.26`, original variants and accepted-use references. Check-target parameter already retained separately under M0.29.

**REMOTE02 — genuine transports.** Two independent persistent `unshare+bwrap` profiles: registry R and HTTP Git G. Private loopback only; no external network/models/user state. Registry must supply real npm metadata and gzip tarballs consumed by the unmodified installer. Git must serve a real bare repository through HTTP, with genuine commits/ref movement and fetched Git objects. No `git+file`, preseeded installation, fake CLI outputs or cached-only installation claim.

Use npm registry override `npm_config_registry=http://127.0.0.1:REGISTRY_PORT/`, `npm_config_fetch_retries=0`, `npm_config_fetch_timeout=10000`. Git is noninteractive with `GIT_TERMINAL_PROMPT=0`; private Git configuration. Freeze all environment overrides and fixture bytes.

**REMOTE03 — fixed corpus.** Twenty target captures: ten per profile, exact sequence in annex. Registry target R is `m0r1-remote-plugin@^1.0.0`, resolving initially1.0.0 then1.1.0. G is `git+http://127.0.0.1:GIT_PORT/plugin.git#moving`, initially commitA thenB. Include current/newer/current checks, explicit/omitted selection, successful update, endpoint failure for check/update/add, remove/repeat. Preserve an unrelated configured sentinel throughout.

**REMOTE04 — state/protocol proof.** Start each profile with fresh install/cache/state and published sentinel configuration. Prove initial remote metadata/tarball or Git-object transfer, installed bytes/version, active inventory and setup marker. Advance only the declared remote version/ref. Checks must not install the newer version. Successful update must install B while retaining the configured target string. Failure must retain last successful installation and configuration, subject to actual captured behavior—not assumed rollback. Remove must remove only its entry; repeated remove is idempotent. Explicitly settle reload/activation needed to observe removal.

**REMOTE05 — capture gate/evidence.** Root freezes opaque fixtures, genuine commit IDs, archive hashes, request routes and expected installed/marker bytes before applications. Capture exact source streams/errors before assertion GO; errors may contain private diagnostics. CLI≤180s, activation90s/request≤30s, service start150s/stop90s. No command retries. Record every endpoint request, phase, status, response-byte hash and actual lifecycle outcome. Independent audit covers all owned processes/listeners/paths. Reuse acyclic M0.25 artifact bindings.

**REMOTE06 — acceptance.** One runnable replay unittest, positive and isolated negative validations, all20 captures and transport/state invariants, independent runtime/cleanup attestation, final review CLEAR. Unexpected source outcomes require paired clarification; never silently add allowances. No native/full-command/platform/plugin-compatibility claim.

Technical context: `add` installs before configuration admission; check/update combine package inventory with version checks; remove edits configuration and does not itself resolve a remote. Registry ranges and mutable Git refs are required for meaningful update detection.

# IMPLEMENTATION amendment — M0.26 v1.0.1 (transport superseded by v1.0.2 below)

REMOTE01–06 и20 target captures сохраняются. Registry configuration допускается через private `HOME/.npmrc`:

```text
registry=http://127.0.0.1:REGISTRY_PORT/
fetch-retries=0
fetch-timeout=5000
```

Это заменяет ранее указанные npm env overrides; одновременно два разных источника настроек не применять. Файл/config hash фиксируется.
Git noninteractive settings остаются явно allowlisted: `GIT_TERMINAL_PROMPT=0`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=ABS_OWNED_EMPTY_GITCONFIG`. Пользовательские Git config/credentials недоступны.
Endpoint fixtures можно запускать до CLI: это не plugin activation. Scratch transport capability допустим только в отдельном owned preparation namespace/cache; он не доказывает target fetch.
После09 выполнять публичный location reload и readiness по рецепту ниже;10 только после доказанного удаления.
Различать installed resolution version и package manifest version; не заменять одно другим. Root публикует самостоятельную M0.26 schema, без зависимости тестера от семи-case M0.25 контракта.
Production writes NONE. Ошибки и точные streams остаются capture-pending.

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
