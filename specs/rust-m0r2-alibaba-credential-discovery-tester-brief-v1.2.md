# Public tester brief v1.2 — Alibaba credential discovery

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
/home/btnt51/.bun/bin/bun --no-env-file --config ./bunfig.toml test ./credential-discovery.test.ts
```

Bound120s. Первый failed assertion/setup → STOP/report, затем cleanup. Закрыть
scope/process, удалить owned root, записать actual cleanup. Без Config/model/OAuth/
network APIs. Документарно проверить reference/qualification, изменённую atomic строку
и все их ссылки bounded read/hash выводами. Не читать production targets ссылок.
