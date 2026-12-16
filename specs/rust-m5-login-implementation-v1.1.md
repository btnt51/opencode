# Задание исполнителю v1.1, 6-002

Исполнить только этот атом в продуктовом дереве rust/target/seq-refactor-worktree на ветке epic-six. Рабочее дерево общее, сохранить изменения остальных. Область записи — rust/cli/src/{serve.rs,tui_api.rs,agent.rs,agent/execution.rs} и связанные модули интеграции, rust/bridge-host/{main.ts,sdk.ts} и используемые ими типы bridge. Тесты, их фикстуры и журнал не изменять. Не править внешний checkout с зависимостями. Передать на проверку координатору после форматирования своих файлов, сборку и тесты не запускать.

К. Использовать 2.3.2, ревизия 0cb1d0f04eade50562487292f53f5146cb07734d, packages/protocol/src/groups/integration.ts, packages/server/src/handlers/integration.ts (requireConnectable), packages/core/src/integration.ts (connect/complete/settle) и схемы. Н. Переиспользовать Auth-v1.5 O01/O05 для общего синтетического исхода из specs/rust-m0r1-auth-v15-qualification.json. Для данных условий новый Original не требуется.

Координация принадлежит Rust. Использовать существующий retained Effect runtime с настоящими методами плагина и привязкой к Location. Не воспроизводить hook подставными HTTP-ответами и не выводить токены. Срок жизни подключения в данной проверке ограничен работающим процессом. Новые маршруты диагностики не нужны. Не блокировать HTTP-обработчики ожиданием загрузки плагина. Ответы должны отражать текущее состояние, клиент опрашивает readiness. Защитить выполнение действующей авторизацией TUI и применимой политикой integration.connect, включая deny. Сохранить старые режимы и закрытие ресурсов.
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

## Интеграция

Версии публичного Effect OAuth code-mode совместимы между эталоном и существующим runtime. В bridge-host/sdk.ts сохраняется текущий Location-экземпляр, плагину доступны ctx.integration.transform, editor.method.update, authorize и scope финализатора. Сверить вызовы sdk.integration.oauth с установленным SDK в rust/target/continuation-worktree/packages/. Переиспользовать текущий экземпляр, методы работы с bridge и закрытие ресурсов. Для HTTP и RPC использовать существующие точки в tui_api.rs, agent/execution.rs, agent.rs и bridge-host/main.ts. Только указанные операции с явным контролем доступности. Запрещено передавать публичным клиентам содержимое секретов или открывать общий произвольный прокси. Сохранить изоляцию обычных команд без TUI.

## Уточнение L05

Передать JSON профиля deny в OPENCODE_CONFIG_CONTENT, исключив другие совпадающие политики. Учитываются обычные документы, отдельная маркировка MDM для этого правила не нужна. Цель — integration ID fixture-login. На запуск CLI до ready выделено 70 с, после ready отдельные 10 с для polling регистрации и 10 с на каждый HTTP request.

## Уточнение L01 при холодном старте

После CLI ready клиент опрашивает GET /api/integration/fixture-login в пределах прежних 10 с. До загрузки регистрации допустим HTTP 404 со следующим ответом.

```json
{"_tag":"IntegrationNotFoundError","integrationID":"fixture-login","message":"Integration not found: fixture-login"}
```

Также допустим HTTP 200 с ещё не появившимся методом. Готовность достигнута только после HTTP 200 с OAuth method fixture-code. Затем проверяются остальные обязательные поля L01. Любой другой статус, неверный ответ об ошибке или отсутствие метода к концу срока — провал. Сервер не ждёт загрузки плагина и не заменяет отсутствие регистрации таймаутом или 503. Лимиты на ready, опрос и отдельный запрос сохраняются. Вход выполнять только после готовности.
