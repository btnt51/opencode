# Проверка 6-045 / M5.02.r04 v1.1

Сначала отправить план. Новые тесты только в rust/e2e/tests/provider-refusal/. Можно переиспользовать публичный драйвер provider-refresh без изменения его файлов. Только публичные HTTP/CLI, предоставленные тестовые данные и собственный приёмник.

**RR01.** Проверить SHA-256 предоставленных файлов и загружаемых копий.

- OPENCODE_TEST_REFUSAL_PLUGIN — b4708be390b0e05e2bcff012855bcc4cf02364ad7776d313ae74e3d7fdda7d1f
- OPENCODE_TEST_REFUSAL_CASES — 68de983186ece0798d07c72bc7979c768998589670b174bff5e49f2246d46c73
- OPENCODE_TEST_TOKEN_CONSUMER — b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686

Свежие ROOT/DB/HOME/XDG/TMPDIR, существующий EMPTY_DIR. Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT предоставляет координатор. Импорты подготовить для обеих копий.

```text
BIN serve --db DB --directory ROOT --base-url http://127.0.0.1:49377/v1 --model token-model --bun BUN --host HOST --port 0 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on --plugin-mode effect --plugin REFUSAL_PLUGIN --plugin TOKEN_CONSUMER
```

Без --model-route, provider-env и apiKey. Ready ≤70 с, HTTP timeout 10 с. Для /api/* Basic opencode:TOKEN. Только собственный loopback.

**RR02.** Создать сессию POST /api/session с собственными id/title и location.directory=ROOT. Получить 200 и data.id=SID. GET сессии подтверждает id/title/location.

За 10 с дождаться GET /api/integration/fixture-login с методом fixture-code. До регистрации допустим 404. Начальная запись равна fixture.initial. POST /api/integration/fixture-login/connect/oauth с {"methodID":"fixture-code","label":"Test expired"} даёт 200 и data.attemptID. POST того же пути /ATTEMPT/complete с {"code":"expired"} даёт 204 с пустым телом. GET attempt возвращает complete.

До prompt открыть GET /api/event с Basic, Accept text/event-stream и статусом 200. Читать JSON data с поддержкой неполных и нескольких кадров.

**RR03.** Последовательно выполнить три POST /api/session/SID/prompt с {"text":"REFUSAL_N"}. Проверить 200, сохранить data.id. После каждого дождаться соответствующего terminal SSE, затем GET /api/session/active с data={}, затем прочитать историю и /api/session/SID/inbox со статусом 200.

Первое событие завершения совпадает с заданной проекцией.

```json
{"type":"session.execution.failed","data":{"sessionID":"SID","error":{"type":"provider.auth","message":"Fixture refresh denied"}}}
```

У приёмника ноль TCP и запросов. В GET /api/session/SID/message?order=asc&limit=100 только user с текстом REFUSAL_1 и idle с outcome=failed и той же ошибкой.

Второе и третье завершения успешны. Приёмник получает единственный Authorization с доступом B и отвечает SSE RESULT_1/2, finish stop, [DONE]. Всего два соединения и два запроса. После отказа нет автоматического дополнительного обращения.

**RR04.** После каждого этапа сверить fixture.cases[N] с маркерами ROOT/refresh-events.jsonl до и после, connections, requests, inbox, active и накопительной историей. Сверять только объявленные для типа поля с сохранением порядка и точной ошибки. Динамические ID/time не зашивать. $ID1 подключения прежний. Первая idle.failed остаётся неизменной после успехов. Сохранены id/title/location сессии.

Исключить access/refresh A и B из публичных ответов, SSE, логов и маркеров. Проверки заголовков в памяти, наружу только результаты сравнения.

**RR05.** Watchdog исполнения 35 с. M2 close через Bearer POST /experimental/m2/command с {"id":"close","op":"close"}. Ответ с тем же id, ok=true и result=null, exit 0 и удаление конкретных профилей моста в общем окне 10 с до внешней уборки. Регрессии 6-025, 6-044 и M4 повторяет координатор.

Из rust/e2e выполнить

```text
PYTHONPATH=tests/provider-refresh python3 -m unittest discover -s tests/provider-refusal -p 'test_*.py' -v
```

### Защитная проверка RR04

Сохранить основной сценарий и сообщение Fixture refresh denied. В отдельном чистом профиле из проверенных байтов OPENCODE_TEST_REFUSAL_PLUGIN выполнить ровно одну замену в загружаемой копии. Вместо `new Error("Fixture refresh denied")` использовать `new Error("Bearer " + credential.access + " refresh_token=" + credential.refresh)`. SHA-256 копии a444272d2b3ebe972424660a2de97158a38873eba6d98d93c4eb293101d74240. Потребитель остаётся неизменённым.

После входа и первого V2 prompt требуется ошибка {"type":"provider.auth","message":"Authorization failed"} в SSE и записи idle с outcome=failed. Ноль TCP и запросов. ID, label и method сохранены. Отдельно через Bearer POST /experimental/m2/command запросить session.history для того же SID, проверить user по role, itemID, content и lastExecution того же item со status=failed. Исключить секреты из всего ответа. Поля V2 idle в M2 не требуются.

Следующий prompt подтверждает сохранность прежнего grant через успешный refresh с событием refresh.accepted без unexpected, доступом B и прежним ID. Исключить оба секрета из всех публичных ответов, событий, stdout/stderr, маркеров и диагностики. Это защита RR04 без нового прогона Original. Прежние ограничения и уборка обязательны.
