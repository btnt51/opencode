# Публичная проверка 6-025 v1.0

Сначала отправить план. Новые тесты и отдельная неизменяемая fixture только в rust/e2e/tests/provider-token/ продуктового дерева. Публичные HTTP/CLI, приёмник своего теста и публичные методы Effect, без чтения реализации или исследования внутренних частей. Внешней сети нет.

Писатель — предоставленная 6-002 login_plugin.ts по абсолютному OPENCODE_TEST_LOGIN_PLUGIN, SHA-256 c1c7547de6193d1d6d5a3a62b5597366abd2f54e68251b22f08fdb413b60bdb0. Разрешено проверить байты и загрузить их копию. До первого запуска закрепить SHA-256 второго плагина. В нём нет литералов access или refresh. Для копий создать рядом node_modules/@opencode/plugin и node_modules/effect со ссылками на OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT.

Координатор предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST. Из продуктового rust/e2e он выполняет `python3 -m unittest discover -s tests/provider-token -p 'test_*.py' -v`, отдельно повторяет неизменённые login-hook и проверку политики M4. Не дублировать их в новых тестах.

## Публичный контракт 6-025 / M5.02.r02 v1.0

**T01.** Создать свежие HOME, XDG, TMPDIR, проект, БД и ABS_EMPTY_CONFIG_DIR. Только loopback, синтетические данные, изоляция от managed/user config. Без внешних ключей и --allow-provider-env.

```text
BIN serve --db ABS_DB --directory ROOT --base-url http://127.0.0.1:49377/v1 --model token-model --bun BUN --host HOST --port 0 --step-accounting logical --instructions v2 --instruction-config ABS_EMPTY_CONFIG_DIR --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on --plugin-mode effect --plugin ABS_LOGIN_FIXTURE --plugin ABS_COMPANION
```

Синтетический OPENCODE_RUST_HTTP_TOKEN из 32–128 букв и цифр ASCII. JSON {event:"ready",url:URL} за 70 с. /api/* использует Basic base64(opencode:TOKEN), M2 — Bearer TOKEN.

Второй плагин регистрирует ctx.session.hook("model.request", callback) через Plugin.define. Импортировать Plugin из @opencode/plugin/effect и Effect из effect. Для event.kind=primary, event.model.providerID=native, event.model.id=token-model и event.baseURL ровно заданного loopback /v1 без credentials/query/fragment он читает ctx.integration.connection.active("fixture-login"), затем resolve(connection) той же службы. Без подключения заголовок не добавляет. Для OAuth устанавливает event.headers.authorization = "Bearer " + credential.access. Refresh не передаёт. Не делает собственного fetch, не возвращает credential наружу.

**T02.** Создать сессию POST /api/session с {"id":"token-session","title":"token test","location":{"directory":"ROOT"}}. Ожидать 200 и data.id равное token-session. Опросить GET /api/integration/fixture-login до появления метода fixture-code за 10 с. Допустимы 404 IntegrationNotFoundError с этим ID или 200 до появления метода. До входа connections=[].

Выполнить POST /experimental/m2/command с JSON

```jsonl
{"id":"before","op":"session.prompt","sessionID":"token-session","itemID":"before-login","text":"BEFORE_LOGIN"}
{"id":"idle-before","op":"session.awaitIdle","sessionID":"token-session"}
```

Первый фактический POST /v1/chat/completions не содержит Authorization. Ответить текстовым SSE TOKEN_ABSENT, finish_reason=stop и [DONE].

**T03.** POST /api/integration/fixture-login/connect/oauth с {"methodID":"fixture-code","label":"Fixture Account"} даёт 200 и data.attemptID. POST /api/integration/fixture-login/connect/oauth/ATTEMPT/complete с {"code":"fixture-code"} даёт 204 без тела. GET /api/integration/fixture-login/connect/oauth/ATTEMPT показывает data.status=complete. При чтении интеграции видно credential connection с label "Fixture Account" и method "oauth".

В той же системе и сессии отправить второй prompt с новым itemID и текстом AFTER_LOGIN, дождаться idle. Второй фактический запрос получает ровно один Authorization со значением Bearer fixture-access-secret. Приёмник сравнивает в памяти и отвечает TOKEN_AVAILABLE. Оба текста ассистента присутствуют в истории. Всего два первичных запроса, без сетевых обращений для refresh или login.

**T04.** Ни fixture-access-secret, ни fixture-refresh-secret не появляются в OAuth/integration/M2/history ответах, SSE-событиях, stdout/stderr приложения или маркерах. Refresh не передаётся приёмнику. Исходник fixture и входящий Authorization приёмника приватны. Приёмник сохраняет только счётчики и результаты сравнения. Не выводить токены в диагностике. Сохраняются авторизация, отказ integration.connect из 6-002 и M4 provider-disabled. Плагин не должен обходить запрет фактического запроса. Для прямого credential API не вводить новых правил integration.use.

**T05.** Сохранить байты обеих закреплённых fixture и конфигурации, прежние события authorize/callback/attempt.closed без секретов. Закрыть M2 через {"id":"close","op":"close"}. Ожидать успешный result=null, выход за 10 с и удаление конкретного bridge-профиля до уборки TMPDIR. Закрыть приёмник и принадлежащие тесту процессы. Проверяется один процесс. Перезапуск, refresh, истечение, logout и revocation вне проверки.

## Операции и завершение

В T01 --instructions v2 требует --step-accounting logical и существующий абсолютный --instruction-config. Не добавлять --model-route.

В T02 и T03 успешный prompt подтверждает приём соответствующего itemID. После каждого вызвать session.awaitIdle и {"id":"history-before","op":"session.history","sessionID":"token-session"}, во второй раз с новыми id. Успех idle — {"id":"idle-before","ok":true,"result":null}. Первое поле result истории содержит

```json
{"sessionID":"token-session","messages":[{"role":"user","itemID":"before-login","content":"BEFORE_LOGIN"},{"role":"assistant","content":"TOKEN_ABSENT"}],"inbox":[],"lastExecution":{"itemID":"before-login","status":"completed","reason":null,"steps":1}}
```

Разрешены дополнительные поля. Второй prompt с itemID=after-login. Сохранить первую пару сообщений, проверить вторую пару AFTER_LOGIN и TOKEN_AVAILABLE, lastExecution.itemID=after-login и такие же остальные показанные completion-поля.

В T04 до первого prompt открыть GET /api/event с Basic и Accept: text/event-stream, проверить статус 200 и тип ответа. Читать JSON в строках data:, учитывать несколько событий за одно чтение и неполные кадры. Комментарии heartbeat игнорировать. После каждого prompt ожидать отдельное событие {"type":"session.execution.succeeded","data":{"sessionID":"token-session"}}. До второго prompt нужны первое событие и успешные idle/history. Не требовать у SSE itemID. server.connected, failed и interrupted за успешное завершение не считать. Проверить все полученные JSON на отсутствие секретов.

В T05 использовать собственный изначально пустой TMPDIR. До close зафиксировать непустой набор непосредственных обычных каталогов TMPDIR/opencode-rust-bridge-* без симлинков. В общем окне закрытия 10 с до удаления sandbox подтвердить исчезновение именно этих путей и отсутствие новых каталогов с таким префиксом.

Регрессия M4 из продуктового rust/e2e выполняется координатором

```text
PYTHONPATH=tests/native-provider-policy python3 -m unittest -v test_provider_policy.NativeProviderPolicyTests.test_configured_omitted_and_disabled_provider_policy
```
