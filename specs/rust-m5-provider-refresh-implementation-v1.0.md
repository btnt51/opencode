# Реализация 6-044 / M5.02.r03 v1.0

В продуктовом дереве rust/target/seq-refactor-worktree проверить RF01–RF05. Разрешены только rust/cli/src/** и rust/bridge-host/**. Тестами владеет отдельный проверяющий. Не менять тесты, эталоны, задания, зависимости и чужие изменения. Если поведение уже реализовано, передать координатору на проверку без правок. При изменениях выполнить rustfmt. Запуски выполняет координатор.

Переиспользовать существующий путь SDK refresh. Сохранить ограничения consumer по primary, provider, model, baseURL и M4. Запрещены имитация выдачи credential, новый публичный refresh endpoint и API чтения секрета. Воспроизвести реальный active/resolve без собственного ключа модели.

В 2.3.2 на 0cb1d0f04eade50562487292f53f5146cb07734d см. packages/core/src/integration.ts:699–713, credential.ts:32–34,160–181. Наблюдение с expires=1 закреплено в specs/evidence/rust-m5/6-044/reference.json.gz и public.json. Отказ, logout, повтор после 401, конкуренция и restart вне проверки. Новый Original не нужен. Ниже приведены условия внешней проверки.

## Проверка 6-044 / M5.02.r03 v1.0

**RF01.** Проверить SHA-256 предоставленных файлов и реально загружаемых копий.

- OPENCODE_TEST_REFRESH_PLUGIN — 5bc0fd9c4dab6cbb1d746d7452e7ed01b563935f68b9b28b267c38dbb8a8ea8a
- OPENCODE_TEST_TOKEN_CONSUMER — b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686
- OPENCODE_TEST_REFRESH_CASES — c47db1270faf7bc02bccd39bc0dee8c800cacac3e3d7ab6ea73cc64dbc7431d7

Все пути абсолютные. Импорты подготовить через OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT. Свежие ROOT/DB/HOME/XDG/TMPDIR, существующий EMPTY_DIR, без provider/login env и настроенных ключей.

```text
BIN serve --db DB --directory ROOT --base-url http://127.0.0.1:49377/v1 --model token-model --bun BUN --host HOST --port 0 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on --plugin-mode effect --plugin REFRESH_PLUGIN --plugin TOKEN_CONSUMER
```

Не добавлять --model-route. Ready ≤70 с, HTTP timeout 10 с. Для /api/* Basic opencode:TOKEN, для M2 Bearer TOKEN. Только собственный loopback-приёмник. URL авторизации fixture не открывать.

**RF02.** За общее окно 10 с дождаться GET /api/integration/fixture-login с методом fixture-code. До регистрации допустим 404. Начальное содержимое совпадает с fixture.initial.

POST /api/integration/fixture-login/connect/oauth с {"methodID":"fixture-code","label":"Test expired"} даёт 200 и data.attemptID. POST того же пути /ATTEMPT/complete с {"code":"expired"} даёт 204 с пустым телом. GET attempt возвращает data.status=complete. Сохранить ID первого подключения.

**RF03.** Создать одну Session через POST /api/session и взять data.id. Последовательно выполнить M2 session.prompt с разными itemID и текстами REFRESH_1, REFRESH_2, REFRESH_3. После каждого вызвать session.awaitIdle и session.history. Перед третьим выполнить второй login с label Test valid и code valid.

Приёмник /v1/chat/completions проверяет path/model и единственный Bearer Authorization со значениями B, B, C по порядку. Ответы RESULT_1/2/3 через текстовый SSE с finish stop и [DONE]. Синтетические значения для сравнения заданы в предоставленном плагине. Сохранять только результаты сравнений.

Сверить каждый fixture.cases[] с событиями ROOT/refresh-events.jsonl до и после, requests и полными массивами connections. Подставить ID согласованно вместо $ID1 и $ID2. ID1 сохраняется после refresh. Второй вход создаёт другой ID2. Порядок ID2, ID1. Всего один refresh, два authorize и два callback.

**RF04.** Подтвердить приём каждого item. В M2 history проверить у user поля role, itemID и content, у assistant поля role и content. Сохранены все три пары. lastExecution соответствует текущему item, completed, reason null. Подтвердить отдельное SSE успешного исполнения после каждого prompt как в публичной оболочке 6-025. Исключить все синтетические access и refresh из публичных ответов, событий, stdout/stderr, диагностики, маркеров и остальных заголовков и тела запроса.

**RF05.** Watchdog исполнения 35 с. Штатный M2 close с подтверждением за 10 с, exit 0. Конкретные bridge-профили исчезли до собственной уборки. После close новых запросов нет. Регрессии 6-002, 6-025 и M4 повторяет координатор.

Из rust/e2e выполнить

```text
PYTHONPATH=tests/provider-token python3 -m unittest discover -s tests/provider-refresh -p 'test_*.py' -v
```

### Публичные операции RF03–04

POST /api/session с {"id":"refresh-session","title":"Refresh test","location":{"directory":"ABS_ROOT"}} даёт 200 и data.id=refresh-session. Входы через RF02. Для M2 использовать POST /experimental/m2/command.

```jsonl
{"id":"prompt-1","op":"session.prompt","sessionID":"refresh-session","itemID":"refresh-item-1","text":"REFRESH_1"}
{"id":"idle-1","op":"session.awaitIdle","sessionID":"refresh-session"}
{"id":"history-1","op":"session.history","sessionID":"refresh-session"}
```

Ответы с тем же внешним id и ok=true. Приём подтверждают sessionID и itemID в result, idle возвращает null, history возвращает историю с пустым inbox и lastExecution.steps=1. Заменять номера при следующих вызовах. До первого prompt открыть GET /api/event с Accept text/event-stream. Ждать session.execution.succeeded для data.sessionID после каждого prompt. Следующее исполнение после SSE, idle и history. Завершить M2 через {"id":"close","op":"close"} и получить {"id":"close","ok":true,"result":null}.
