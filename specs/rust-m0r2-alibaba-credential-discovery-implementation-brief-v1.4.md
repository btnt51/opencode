# Implementation brief v1.4 — Alibaba credential discovery

Task `M0.32.r02.provider-alibaba.credential-discovery`, CD01–06, общий budget14,
attempt2. Attempt1 unsuccessful сохранена без изменений. Production NONE.

- **CD01.** Различать Core bundled env `[DASHSCOPE_API_KEY]`, Config replacement
  env-list и отдельный lazy AI fallback explicit auth/apiKey → DASHSCOPE → ALIBABA.
  Наблюдение ручной регистрации не доказывает runtime Config/catalog ingestion.
- **CD02.** Tester владеет только `rust/e2e/tests/provider-discovery/`: тест,
  Bun config, dependency links и результаты. Публичные imports: Integration,
  Credential, Bus, LayerNode, Global, Effect. Использовать
  `LayerNode.compile(LayerNode.group([Integration.node, Credential.node, Bus.node]),
  {replacements:[Global.node.replace(Global.layerWith(paths))]})`.
  Все девять paths: home/data/cache/config/state/tmp/bin/log/repos внутри fresh
  owned root. Настоящий штатный SQLite `:memory:`. Без mocks/test helpers.
  `paths` — plain object с девятью string fields=path.join(root,field).
  compile возвращает Layer; body выполняется через
  `Effect.runPromise(Effect.gen(...).pipe(Effect.provide(layer),Effect.scoped))`.
  `yield* Integration.Service` внутри body; root удалить после Promise/scope closure.
  Pinned public dependencies, matching effect4.0.0-rc.112, без install.
  Bun1.4.2 отдельным процессом с безопасным явно заданным env до imports:
  PATH/locale, owned XDG_DATA_HOME/XDG_CACHE_HOME/XDG_CONFIG_HOME/XDG_STATE_HOME/TMPDIR,
  только synthetic test vars. HOME/CODEX_HOME не назначать; user credentials
  не наследовать. Не импортировать AppNodeBuilder и не приобретать Config/model graph.
  Собственный bunfig: `[test]`, `root="."`, `preload=[]`.
- **CD03.** В одном scoped запуске зарегистрировать alibaba/name Alibaba:
  1. names `[CD_ALIBABA_A]`, A отсутствует → connections[], active undefined.
  2. A=ENV_A → env connection A, active A, resolve key ENV_A.
  3. Удалить A → resolve прежней connection undefined.
  4. A/B заданы; names=[] → connections[], active undefined.
  5. names=[B,A] → connections B,A; active B; resolve ENV_B.
  Actual записывать до assertions, undefined как `{kind:"undefined"}`.
  Bound120s; первый failure завершает попытку, затем только cleanup/report.
  Scope/process закрыть, owned root удалить, actual cleanup сохранить.
- **CD04.** Saved sorting, missing saved ID, credential injection остаются K.
  Generic accepted CLI store/switch N применим только к matching components;
  не заявлять новый SQL-ordering/ModelResolver/login/refresh N.
- **CD05.** Отсутствие credentials не равно немедленной auth error.
  Native Alibaba и legacy package имеют разную применимость условного Auth.none;
  AI fallback отдельный от Core discovery.
- **CD06.** Все пять фаз фактически выполнены, pinned identity/setup/result/cleanup
  сохранены, independent documentary QA и source review CLEAR. Закрывается только
  registered-Integration N-gap. Config ingestion, catalog availability, model
  selection, refresh и provider requests не принимаются этим актом.

Координатор владеет `specs/rust-m0r2-alibaba-credential-discovery-*`, matching
evidence, собственной записью counter и одной atomic leaf-строкой.
QA: только public-cases/qualification metadata, изменённая строка и link identity.
Parent/matrix counts и11 unrelated guards неизменны. Fresh tester сначала план.

## Analyst addendum v1.4 — CD02–03

Attempt1 exit0 без observations не доказывает выполнение. Её test/config/run/cleanup
сохранены в results/attempt1. Common attempt2 зарезервирована до исправлений.
Начальный registry может быть пустым. До assertions явно зарегистрировать alibaba
и synthetic env-method; automatic Config/catalog bootstrap не ожидается.
Methods/declarations отличаются от discovered connections. DASHSCOPE default —
К, а не connection отсутствующей переменной. Не добавлять pre-registration assertions.
Node imports default/named, без star namespace. Active сравнивать с ожидаемой
connection по значению; N03 действительно resolve ранее полученную connection.

В attempt2 coordinator выполнил и сохранил safe-env diagnostics --version/--help/
test --help: непустой stdout и exit0 для всех трёх, Bun1.4.2. Справка задаёт
`bun <command> [...flags] [...args]` / `bun test [flags] [patterns]`; test ставится
перед flags. Причина silent invocation1 пока не доказана; flags не объявляются
доказанной причиной. Точная разрешённая однократная команда attempt2:

```sh
/home/btnt51/.bun/bin/bun test --no-env-file --no-install --config ./bunfig.toml --timeout 120000 --bail=1 ./credential-discovery.test.ts
```

Safe env/own config/120s total и все CD01–06 сохранены. Не повторять diagnostics
без необходимости и target без новой reservation. Runtime PASS требует пяти actual
observations и closure/cleanup; одного exit0 недостаточно.

Публичное уточнение analyst CD02–03 до запуска: `editor.update(id, callback)` —
upsert. При отсутствии создаёт descriptor `{id,name:id}`; callback достаточно
задать `entry.name="Alibaba"`. Другие optional fields не обязательны. Далее
`editor.method.update({integrationID:id,method:{type:"env",names:["CD_ALIBABA_A"]}})`.
Оба editor вызова синхронны; enclosing `service.transform` выполняется через yield*.

## Analyst documentary supplement v1.4 — CD01–06 неизменны

Coordinator публикует `specs/evidence/rust-m0r2-alibaba-credential-discovery/public-cases.json`: только
публичные expected outcomes K01–11/N01–05, K/N и applicability/limits, без private
symbols/source locators. Tester сверяет все эти cards, пять N с собственными actual
observations, qualification metadata и изменённую atomic строку. Source reference,
source-map и source-review НЕ открывать; такие ссылки проверять только existence/hash,
без чтения содержимого. Reviewer получает BOTH briefs + полный reference/source-map,
actual runtime/QA/diff. Public QA не утверждает самостоятельную проверку исходников.
Новых runtime runs, требований или budget cycle не требуется.

## Analyst root recheck v1.4 — attempt3, documentary correction only

Actual source/runtime CD01–06 unchanged. Runtime2 (1test/11assertions/5phases) PASS;
overall attempt2 unsuccessful because QA receipt has unclosed N05 object before
array end. Serialization defect does not contradict observed discovery behavior.
Invalid receipt2 and its hash remain unchanged. After reservation3 tester writes
NEW results/attempt3/public-qa.json by JSON.stringify/json.dumps, parses it with
standard JSON parser beforehandoff, binds exact runtime2/observations2 and reviewed
qualification/public-cases hashes. Reuse five actual N phases; no new runtime run
is permitted/needed. Distinguish runtime2 PASS from failed attempt2 and finalization3.
Source-review findings2 reusable by unchanged identities; unfinished review not CLEAR.
Review remaining/affected QA/integration metadata3, preserve all budgets/histories.
First failure ends3. Historical invocations above describe prior runs, not permission
to execute them again in attempt3.
