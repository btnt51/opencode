# Alibaba: credential discovery — M0.32.r02

Task `M0.32.r02.provider-alibaba.credential-discovery`, CD01–06.
Original pin `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Применять [порядок анализа](rust-original-evidence-policy.md#analysis-card).
Каноническое решение и фактические результаты — в
[qualification](rust-m0r2-alibaba-credential-discovery-qualification.json).

## Вопрос, источники и оставшееся наблюдение

Как Core обнаруживает/выбирает/разрешает Alibaba credentials при отсутствии
сохранённых ключей, и чем это отличается от lazy auth fallback AI package?
Публичная [документация Alibaba](../rust/target/v2-baseline/packages/ai/README.md:158)
описывает fallback, но не доказывает Core discovery. Поэтому исследованы закреплённые
Core catalog/config/Integration/Credential/ModelResolver и AI auth declarations.
Источники и их SHA — в [source map](evidence/rust-m0r2-alibaba-credential-discovery/sources1.json).
Здесь К означает прослеженный контракт, Н — реально выполненное наблюдение.

Имеющийся [принятый switch-V](rust-m0r1-auth-route-switch-v-qualification.json)
доказывает generic CLI stored-credential switching/preservation на этом pin.
Он не доказывает перечисленные ниже пять env-фаз для зарегистрированного Alibaba.
Новый запуск нужен ровно для них: настоящий Integration/Credential/Bus graph,
in-memory SQLite, собственная ручная регистрация, synthetic env. Config/catalog
plugins не запускаются, providers/модели/сеть не вызываются. Это применимое
компонентное наблюдение публичного Integration API, не end-to-end bootstrap.

## Конечные К-карточки

Пути ниже относительны закреплённому checkout `rust/target/v2-baseline/`.
Параметры в таблице — символические входы, не пользовательское окружение.

| ID | Вход → контракт | Основание и границы |
| --- | --- | --- |
| K01 | Bundled Alibaba → env-list `[DASHSCOPE_API_KEY]`; `ALIBABA_API_KEY` сам по себе в этот список не входит | `packages/core/src/models-dev/snapshot.txt`, `/alibaba/env`; `plugin/models-dev.ts:34–49,76–87`. Catalog npm=`@ai-sdk/openai-compatible`; этот metadata факт не является запуском adapter |
| K02 | Config `provider.env` отсутствует → список не заменяется; задан (в том числе[]) → env-method заменён ровно этим списком | `packages/core/src/config/plugin/provider.ts:23–39`, `integration.ts:300–325`. Actual Config ingestion этим тестом не выполняется |
| K03 | Нет saved; объявленная env отсутствует либо пуста → connections[]; active undefined | `packages/core/src/integration.ts:358–371,678–686`. Только непустые process.env значения; отсутствие не является auth error |
| K04 | Объявлены `[DASHSCOPE_API_KEY]`, оба ключа заданы → только DASHSCOPE; объявлены `[ALIBABA_API_KEY,DASHSCOPE_API_KEY]` → обе env connections в этом порядке, active первая | `packages/core/src/integration.ts:358–371,678–686`. Отдельно от AI fallback; без saved credentials |
| K05 | Saved credentials сортируются descending active, time_created, id; затем env в порядке declaration. Active — первый элемент общей проекции | `packages/core/src/credential.ts:87–94` ascending SQL + `integration.ts:358–371` reversal. Это К, новый SQL-ordering N не заявлен; generic switch-V имеет более узкую собственную приёмку |
| K06 | Env connection выбрана, затем её значение исчезло/опустело → resolve undefined. Другая env connection автоматически внутри resolve не выбирается | `packages/core/src/integration.ts:681–690`. Resolve читает имя переданной connection, а не повторяет active selection |
| K07 | Передан saved credential ID, которого нет → resolve undefined; существующее key credential → сохранённое value | `packages/core/src/integration.ts:687–690`, `credential.ts:96–99`. OAuth refresh не входит в этот исход |
| K08 | Native model с resolved key: после merge/filter configured auth slots accessToken/apiKey/authToken удаляются и native credential projection пишет apiKey=credential.key | `packages/core/src/model-resolver.ts:198–235,303–315`. Это К пути сборки settings; ModelResolver, package load и request auth не выполнялись |
| K09 | Явный AI auth override имеет приоритет; иначе apiKey, затем DASHSCOPE, затем ALIBABA составляют lazy bearer definition | `packages/ai/src/providers/alibaba.ts:94`; `route/auth-options.ts:57–68`; README:158–159. Empty/error/config-resolution semantics и успешный сетевой auth этим правилом не утверждаются |
| K10 | Auth.none применяется только если activation=enabled AND resolved credential undefined AND нет непустого configured auth string AND package входит в usesAPIKeyAuth | `packages/core/src/model-resolver.ts:359–380,418–458`. Configured apiKey/authToken/accessToken непустого string отменяет этот conditional override |
| K11 | Bundled legacy `@ai-sdk/openai-compatible` входит в usesAPIKeyAuth; native `@opencode/ai/providers/alibaba` не входит. Поэтому один вывод об absence для обоих путей неверен | Те же locators и catalog `/alibaba/npm`. При enabled/без credential/configured auth условный Auth.none возможен у legacy; для native этим predicate не назначается. При иных условиях исходный route сохраняется; auth error/успешный fallback не выдумываются |

Это конечный ответ на source-часть discovery. Новый Original не нужен для K01–K11:
для указанных условий достаточно точных ветвлений; это не Н и не runtime PASS
ModelResolver/AI. Будущий фактический запрос или Config ingestion проверяется
своим владельцем и не закрывается ссылкой на эту таблицу.

## Пять необходимых Н-карточек

Используются только `CD_ALIBABA_A=ENV_A`, `CD_ALIBABA_B=ENV_B` и `alibaba` registration.
Нет saved credentials; все фазы в одном scoped настоящем graph. Undefined в записи
обозначается `{ "kind": "undefined" }`. Публичные signatures и операция — в
[tester brief](rust-m0r2-alibaba-credential-discovery-tester-brief-v1.4.md).

| ID | Вход | Ожидаемое наблюдение |
| --- | --- | --- |
| N01 | names[A], A отсутствует | connections[]; active undefined |
| N02 | A=ENV_A | connections[A]; active A; resolve `{type:"key",key:"ENV_A"}` |
| N03 | удалить A после получения connection | resolve прежней A connection undefined |
| N04 | A/B заданы, names заменены на[] | connections[]; active undefined |
| N05 | names[B,A] | connections[B,A]; active B; resolve `{type:"key",key:"ENV_B"}` |

Actual results сохраняются до assertions. Scope закрывается до удаления owned root;
состояние cleanup и terminal child result фиксируются даже при failure. Bound120s,
первый failure завершает попытку. Синтетические XDG/TMPDIR/Global paths задаются
до imports, HOME/CODEX_HOME не назначаются, пользовательские credential variables
не наследуются; Bun не читает .env. Узкий graph compiled через public LayerNode,
единственная замена — настоящая Global.layerWith с девятью owned paths.

Применимость Н01–05 ограничена зарегистрированным Integration graph. Config ingestion,
каталог/availability, OAuth/login/refresh, selected model, adapter wire auth и media
остаются у соответствующих r02/r03/r05/r06/M0.33/M0.34. Шаблон r02 и M0.32 не
принимаются по одному provider-компоненту. Parent counts и принятые акты не меняются.

## Фактический результат attempt2

[Actual observations](../rust/e2e/tests/provider-discovery/results/attempt2/observations.json)
содержат все N01–05 в указанном порядке и с точными expected values.
[Запуск](../rust/e2e/tests/provider-discovery/results/attempt2/run.json): Bun1.4.2,
один тест/11assertions, exit0, timeout не сработал.
[Cleanup](../rust/e2e/tests/provider-discovery/results/attempt2/cleanup.json):
scoped Effect Promise завершён, owned root удалён.
Код и hashes результатов перечислены в qualification; dependencies сверены
[отдельно по links/package identity](evidence/rust-m0r2-alibaba-credential-discovery/dependency-identities2.json).
Это фактическое компонентное Н, а не повышение всех source-карточек до Н.

Attempt1 [сохранена как unsuccessful](evidence/rust-m0r2-alibaba-credential-discovery/failure1.json):
exit0 при пустых stdout/stderr и без observations не доказывал исполнение.
Её test/config/run/cleanup находятся в results/attempt1 и не переписаны.
Во второй попытке использована подтверждённая локальным help command-first
invocation; причина silent invocation1 отдельно не установлена.
Runtime PASS остаётся отдельным gate от documentary QA/source review и canonical acceptance.

Attempt2 целиком [unsuccessful из-за JSON receipt QA](evidence/rust-m0r2-alibaba-credential-discovery/failure2.json),
при сохранённом runtime PASS. Root recheck analyst установил serialization defect,
не расхождение discovery. В attempt3 повторного runtime запуска нет: корректируется
только documentary receipt, source findings2 переиспользуются при неизменных hashes,
а незавершённые gates проходят до canonical acceptance.
