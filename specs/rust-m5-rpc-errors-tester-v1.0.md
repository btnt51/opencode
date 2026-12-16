# Публичная проверка 6-032 v1.0

Сначала отправить план. Новые файлы только в rust/e2e/tests/rpc-error-propagation/. Реализацию не читать. Linux ARM64. Изолированные workspace и TMPDIR. Исключить сеть, модель, учётные данные и продуктовую БД. Разрешено повторно использовать неизменённую собственную публичную оболочку JSONL из tests/rpc-cancellation/.

Предоставляются абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT. Для двух последних создать ссылки node_modules/@opencode/plugin и node_modules/effect рядом с копией плагина. Пакеты не менять.

Координатор запустит из продуктового rust/e2e `PYTHONPATH=tests/rpc-cancellation python3 -m unittest discover -s tests/rpc-error-propagation -p 'test_*.py' -v` и прежние проверки M1c в окружении с их зависимостями.

## Публичный контракт 6-032 / M5.13.r03 v1.0

**ER01–ER02.** Объявленная ошибка метода должна дойти до плагина через реальный RPC. Неизменённый тест BridgeM1CTest.test_declared_builtin_method_errors_are_catchable_by_public_type проверяет Promise. Плагин ловит объявленную ошибку вызова opencode.bridge.state.put с пустым ключом и возвращает {"errorType":"INVALID_REQUEST"}. Координатор повторит этот сценарий и test_promise_and_effect_reentry_is_instance_scoped_and_reload_retains_state.

**ER03.** Дополнить проверкой публичного Effect. Образец для предоставленного Effect 4.0.0-rc.112

```ts
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: {
    put: {
      input: Schema.Unknown,
      output: Schema.Unknown,
      errors: {
        INVALID_REQUEST: Schema.Unknown,
        LIMIT_EXCEEDED: Schema.Unknown,
        INVALID_HANDLE: Schema.Unknown,
        TIMEOUT: Schema.Unknown,
      },
    },
  },
  events: {},
})
const fixture = Rpc.define({
  id: "fixture.rpc.error.effect",
  methods: { probe: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})
export default Plugin.define({
  id: "fixture.rpc.error.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc.register(fixture, {
      probe: (input) => ctx.rpc(state).put(input).pipe(
        Effect.catch((error) => Effect.succeed({ errorType: error.type })),
      ),
    })
  }),
})
```

Закрепить SHA-256 плагина до запуска, сверить после завершения. Выполнить `$OPENCODE_RUST_BIN bridge --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST"`. Последовательно отправлять JSONL, ожидая каждый ответ.

```jsonl
{"id":"open","op":"instance.open","mode":"effect","directory":"ABS_WORKSPACE","plugins":["ABS_EFFECT_FIXTURE"]}
```

За 60 с должен прийти тот же id, ok true и непустой result.instance. Далее

```jsonl
{"id":"bad","op":"rpc.call","instance":"HANDLE","rpcID":"fixture.rpc.error.effect","method":"probe","input":{"key":"","value":true},"timeoutMs":5000}
{"id":"bad","ok":true,"result":{"errorType":"INVALID_REQUEST"}}
```

Требуется точный ответ. Внешние ok false, CALL_FAILED, TIMEOUT и иной тип не подходят. Затем тем же методом и дескриптором передать {"key":"after-error","value":{"ok":true}} с новым внешним id и получить успешный result {"revision":1,"value":{"ok":true}}. Неверный вызов не расходует ревизию.

**ER04.** Объявленная ошибка метода отличается от ошибки внешнего транспорта. Дополнительные классы ошибок, отмена, нагрузка, reload и HTTP вне этой проверки.

**ER05.** Передать {"id":"close","op":"close"}. В течение 5 с получить тот же id, ok true, result null, exit 0 и исчезновение замеченных профилей TMPDIR/opencode-rust-bridge-* до очистки. Читать stdout до EOF и исключить повторы. Проверить завершение хоста и дочерних процессов.
