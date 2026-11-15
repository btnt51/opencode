# Public tester brief v1.4 — Alibaba credential discovery

Task `M0.32.r02.provider-alibaba.credential-discovery`, CD01–06. Сначала вернуть
план. Владение только `rust/e2e/tests/provider-discovery/`. Production/source/старые
test helpers не читать. Разрешены documented public imports и вызовы.

**CD01.** Наблюдается зарегистрированный Alibaba integration. Core standard
env-list `[DASHSCOPE_API_KEY]`, explicit replacement env-list и отдельный AI fallback
explicit auth/apiKey → DASHSCOPE → ALIBABA различаются. Тест не доказывает runtime
загрузку пользовательского Config/catalog.

**CD02. Публичный fixture.** Imports:
`@opencode/core/integration` Integration; `@opencode/core/credential` Credential;
`@opencode/core/bus` Bus; `@opencode/util/effect/layer-node` LayerNode;
`@opencode/util/global` Global; `effect` Effect; `bun:test`.

```ts
LayerNode.compile(
  LayerNode.group([Integration.node, Credential.node, Bus.node]),
  { replacements: [Global.node.replace(Global.layerWith(paths))] },
)
```

Задать owned paths home,data,cache,config,state,tmp,bin,log,repos.
Настоящий in-memory SQLite, без mocks/существующих helpers.
`paths` — plain object с этими девятью строковыми полями; каждое значение
`path.join(root, field)`, где root — собственный временный каталог, path —
публичный Node API. `LayerNode.compile` синхронно возвращает Effect Layer.
Публичный execution pattern (уточнение analyst CD02 до первого запуска):

```ts
await Effect.runPromise(
  Effect.gen(function* () {
    const service = yield* Integration.Service
    // Все пять фаз используют service в этом одном scoped body.
  }).pipe(Effect.provide(layer), Effect.scoped),
)
```

Promise завершается после scope closure при успехе или ошибке. После него удалить
owned root в finally. Уточнение setup не меняет CD01–06 и не назначает retry.
Публичные signatures:
- `Integration.ID.make(string)` → ID синхронно; `Integration.Service` → Effect service.
- `service.transform(callback)` → Effect<Registration, never, Scope>; callback sync.
- `editor.update(id, callback)` → void; callback меняет публичный descriptor.
- `editor.method.update({integrationID,method:{type:"env",names:string[]}})` → void.
- `service.get(id)` → Effect<Info|undefined>.
- `service.connection.active(id)` → Effect<Connection|undefined>.
- `service.connection.resolve(connection)` → Effect<Credential.Value|undefined,AuthorizationError>.

```ts
yield* service.transform((editor) => {
  editor.update(id, (entry) => { entry.name = "Alibaba" })
  editor.method.update({ integrationID: id, method: { type: "env", names: ["CD_ALIBABA_A"] } })
})
```

**CD03. Пять actual наблюдений в одном scoped Effect.**

| Вход | Ожидаемый результат |
| --- | --- |
| names[A], A отсутствует | get.connections[]; active undefined |
| A=ENV_A | connections[{type:"env",name:"CD_ALIBABA_A"}]; active A; resolve{type:"key",key:"ENV_A"} |
| A удалена после получения connection | resolve прежней connection undefined |
| A/B заданы, names заменены на[] | connections[]; active undefined |
| names[B,A] | connections B,A; active B; resolve{type:"key",key:"ENV_B"} |

Только собственные synthetic env `CD_ALIBABA_A/B` (B=ENV_B).
Actual записывать до assertions. Undefined → `{kind:"undefined"}`, не null.

**CD04–05.** Остальные карточки имеют K либо matching generic N: saved ordering,
missing saved ID, model credential injection/package-dependent absence не становятся
результатами этого запуска. Отсутствие credential не означает автоматическую auth error.

**CD06.** Dependencies разрешать в предоставленный pinned baseline, без install.
Отдельный процесс с безопасным явно заданным env до imports: owned XDG/TMPDIR,
PATH/locale. HOME/CODEX_HOME не назначать, user credentials не наследовать.
Собственный bunfig.toml: `[test]`, `root="."`, `preload=[]`.
Из dedicated directory выполнить один:

```sh
/home/btnt51/.bun/bin/bun test --no-env-file --no-install --config ./bunfig.toml --timeout 120000 --bail=1 ./credential-discovery.test.ts
```

Bound120s. Первый failed assertion/setup → STOP/report, затем cleanup. Закрыть
scope/process, удалить owned root, записать actual cleanup. Без Config/model/OAuth/
network APIs. Документарная QA уточнена ниже: только публичные cases/metadata и atomic строка.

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
