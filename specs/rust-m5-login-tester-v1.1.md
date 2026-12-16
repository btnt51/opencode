# Публичное задание тестировщику v1.1, 6-002

Сначала отправить план тестов и дождаться сигнала. Изменять только rust/target/seq-refactor-worktree/rust/e2e/tests/login-hook/. Только публичные HTTP и CLI, без чтения или поиска продукта, отладчиков, исследования внутренних частей и скрытых помощников. Python stdlib unittest и собственная неизменяемая TypeScript-фикстура. Координатор запускает из продуктового rust/ команду python3 -m unittest discover -s e2e/tests/login-hook -p 'test_*.py' -v. Не печатать приватные ошибки и секреты, включая синтетические.

Временный каталог с отдельными проектом, БД и копией фикстуры. Создать в нём node_modules/@opencode/plugin и node_modules/effect как символические ссылки на переданные OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT. Использовать публичные импорты Plugin из @opencode/plugin/effect, Effect из effect. Для регистрации через Plugin.define применять ctx.integration.transform и editor.method.update с OAuth authorize и callback. В ctx.location.directory вести журнал через node:fs/promises. Регистрировать финализатор Effect.addFinalizer в authorize.
## Публичный контракт 6-002, M5.02.r01, v1.1

Один результат — успешный вход по коду через зарегистрированный метод OAuth плагина Effect. Только изолированное окружение, временный профиль, синтетические данные, без открытия URL или обращений к модели и внешним сервисам. Профиль запуска
```text
OPENCODE_RUST_BIN serve --db ABS_DB_FILE --directory ABS_PROJECT --base-url http://127.0.0.1:19099/v1 --model fixture --bun OPENCODE_BUN --host OPENCODE_BRIDGE_HOST --port 0 --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on --plugin-mode effect --plugin ABS_FIXTURE_TS
```
Заменить пути абсолютными. Передать синтетический OPENCODE_RUST_HTTP_TOKEN из 32–128 букв и цифр ASCII. Дождаться строки JSON event=ready с url на loopback. У запросов /api/* ровно один Authorization: Basic BASE64("opencode:"+TOKEN), без Origin. POST с JSON и Content-Type application/json.

- **L01.** Плагин fixture.login регистрирует integration fixture-login с name="Fixture Login" и методом {"id":"fixture-code","type":"oauth","label":"Fixture Code"}. Клиент опрашивает GET /api/integration/fixture-login до появления метода, connections=[]. Проверить также GET /api/integration. Использовать форму {location,data}.
- **L02.** POST /api/integration/fixture-login/connect/oauth с {"methodID":"fixture-code","label":"Fixture Account"}. Вызван authorize. Ответ 200, в data непустой attemptID, mode="code", url="https://fixture.invalid/authorize", instructions="Enter fixture-code", time.expires минус time.created ровно 600000 мс. GET /api/integration/fixture-login/connect/oauth/:attemptID возвращает 200 и data.status="pending". Подключений пока нет.
- **L03.** POST /api/integration/fixture-login/connect/oauth/:attemptID/complete с {"code":"fixture-code"} вызывает callback, который возвращает {"type":"oauth","methodID":"fixture-code","access":"fixture-access-secret","refresh":"fixture-refresh-secret","expires":4102444800000}. Ответ 204 без тела. Статус complete с прежним time. У интеграции единственное подключение типа credential с непустым id, label="Fixture Account" и method="oauth". Синтетические access и refresh не должны попадать в ответы, stdout или stderr.
- **L04.** Плагин пишет в принадлежащий профилю login-events.jsonl по одной записи {"event":"authorize"}, {"event":"callback","code":"fixture-code"}, {"event":"attempt.closed"} в таком порядке. Последняя запись — финализатор области авторизации. Без токенов. Файлы плагина и конфигурации не меняются.
- **L05.** Новый профиль с {"policies":[{"action":"integration.connect","resource":"fixture-login","effect":"deny"}]}. Прямой GET по ID показывает метод, список скрывает запрещённую интеграцию. Начало входа возвращает 400 с kind="integration_policy" и message="Blocked by configuration policy: connecting fixture-login is not allowed". Нет вызовов плагина, записей журнала входа и подключений.

Ожидание регистрации и каждого HTTP-запроса ограничить 10 с, финализатора и завершения процесса — 5 с. Другие способы входа, неверный код, отмена, конкуренция, refresh, logout, использование токена и перезапуск не входят в этот результат.

## Уточнение L05

Передать JSON профиля deny в OPENCODE_CONFIG_CONTENT, исключив другие совпадающие политики. Учитываются обычные документы, отдельная маркировка MDM для этого правила не нужна. Цель — integration ID fixture-login. На запуск CLI до ready выделено 70 с, после ready отдельные 10 с для polling регистрации и 10 с на каждый HTTP request.

## Публичный пример регистрации L01 и L04

Операции editor синхронные. Обработчик authorize и callback возвращают Effect. Финализатор регистрируется в области одной попытки.

```ts
import { Credential, Integration, Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile } from "node:fs/promises"

export default Plugin.define({
  id: "fixture.login",
  effect: (ctx) =>
    ctx.integration.transform((editor) => {
      const record = (event: string, code?: string) =>
        Effect.promise(() => appendFile(ctx.location.directory + "/login-events.jsonl", JSON.stringify({ event, code }) + "\n"))
      editor.update("fixture-login", (integration) => {
        integration.name = "Fixture Login"
      })
      editor.method.update({
        integrationID: "fixture-login",
        method: { id: "fixture-code", type: "oauth", label: "Fixture Code" },
        authorize: () =>
          Effect.gen(function* () {
            yield* record("authorize")
            yield* Effect.addFinalizer(() => record("attempt.closed"))
            return {
              mode: "code" as const,
              url: "https://fixture.invalid/authorize",
              instructions: "Enter fixture-code",
              callback: (code: string) =>
                Effect.gen(function* () {
                  yield* record("callback", code)
                  return Credential.OAuth.make({
                    type: "oauth",
                    methodID: Integration.MethodID.make("fixture-code"),
                    access: "fixture-access-secret",
                    refresh: "fixture-refresh-secret",
                    expires: 4102444800000,
                  })
                }),
            }
          }),
      })
    }),
})
```

## Уточнение L01 при холодном старте

После CLI ready клиент опрашивает GET /api/integration/fixture-login в пределах прежних 10 с. До загрузки регистрации допустим HTTP 404 со следующим ответом.

```json
{"_tag":"IntegrationNotFoundError","integrationID":"fixture-login","message":"Integration not found: fixture-login"}
```

Также допустим HTTP 200 с ещё не появившимся методом. Готовность достигнута только после HTTP 200 с OAuth method fixture-code. Затем проверяются остальные обязательные поля L01. Любой другой статус, неверный ответ об ошибке или отсутствие метода к концу срока — провал. Сервер не ждёт загрузки плагина и не заменяет отсутствие регистрации таймаутом или 503. Лимиты на ready, опрос и отдельный запрос сохраняются. Вход выполнять только после готовности.
