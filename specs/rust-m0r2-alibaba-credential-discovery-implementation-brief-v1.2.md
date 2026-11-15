# Implementation brief v1.2 — Alibaba credential discovery

Task `M0.32.r02.provider-alibaba.credential-discovery`, CD01–06, общий budget14,
attempt1. Setup уточнён до writer/run, не после failure. Production NONE.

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
QA: собственный reference/qualification, изменённая строка и все их ссылки.
Parent/matrix counts и11 unrelated guards неизменны. Fresh tester сначала план.
