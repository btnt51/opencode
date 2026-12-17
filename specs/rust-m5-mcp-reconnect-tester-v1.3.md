# Публичный контракт M5.16.r04 v1.3 для 6-050

Тесты только в rust/e2e/tests/mcp-reconnect/. Разрешено повторно использовать неизменённые публичные драйверы tests/mcp-auth, tests/mcp-refresh и tests/mcp-ws-call.

**RC01. Запуск**

Абсолютный OPENCODE_TEST_MCP_RECONNECT_CASES указывает на публичный JSON, SHA-256 `e4a9b5d38941b305137a68f4aad9851d51bd5888f3e6789e106f72697c12f5ef`. Переменные OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST задают исполняемые файлы и HOST.

Отдельные ROOT, DB, HOME, XDG и TMPDIR. Доверенные внешние OPENCODE_CONFIG и POLICY, локальный OAuth вход MA03 и синтетическая модель. В CONFIG задать разрешённый legacy remote echo с codemode=false и sandbox.network.mcp.allow=["echo"]. Статический OAuth-клиент, собственные локальные metadata, authorize, token и /mcp по профилю 6-034. POLICY содержит `{"enabled":true,"allow":["echo"]}`. PERMISSIONS содержит

```json
{"projectID":"p","agentRules":[{"action":"echo_echo","resource":"*","effect":"allow"}]}
```

```text
BIN serve --port 0 --db DB --directory ROOT --base-url MODEL_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy read --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --mcp-policy POLICY --permission-config PERMISSIONS
```

Пути абсолютные, EMPTY_DIR существует. Ready до 70 с, отдельный HTTP до 10 с. Клиентский тайм-аут исполнения 35 с ограничивает тест. Для /api/* использовать Basic opencode:TOKEN без Origin с location[directory]=ROOT.

**RC02. Потеря сессии**

Создать три свежие Session. POST /api/session с {"id":"OWN_SESSION","title":"OWN_TITLE","location":{"directory":"ROOT"}} даёт 200 и data.id равный OWN_SESSION. POST /api/session/OWN_SESSION/prompt с {"id":"OWN_ITEM","text":"Check MCP_FIRST","resume":true} даёт 200 и data.id равный OWN_ITEM. Для следующих примеров использовать новые Session и item и соответствующий cases[].prompt. Модель выдаёт указанные call_id, name, arguments, затем finish. После первого успешного случая контролируемый сервер забывает S1. Следующий вызов с S1 получает HTTP 404 до исполнения. Сравнить последовательность нового initialize, initialized, list и повторного вызова с S2. DELETE для S1 не допускается. Третий случай использует S2.

**RC03. Сопоставление**

Сверить все публичные requests, executions и результаты. Ровно три исполнения. Повтор сохраняет arguments и Session ID в params._meta["ai.opencode/sessionID"]. progressToken равен JSON-RPC ID соответствующего запроса. Различать соединения. Во всех шести фактических запросах модели ровно одно объявление echo_echo. Повторные GET /api/mcp, /api/integration и /api/integration/{ID} показывают единственные соответствующие записи, прежний credential ID и connected. Нет новых authorize или token запросов. Пробу GET /mcp с ответом 405 учитывать отдельно.

**RC04. Завершение и запрет**

На каждый положительный пример ровно два запроса модели. После второго запроса и финального ответа опрашивать GET /api/session/active до 200 с data={}. Затем GET /api/session/{sid}/message?order=asc&limit=100 даёт 200 и массив data. Сверить type, assistant с finish=tool-calls и связанным блоком инструмента, затем assistant с finish=stop и блоком {"type":"text","text":"FINISHED_MCP_FIRST"} по cases[].finish. Не скрывать 503 повторным чтением.

В отдельном свежем профиле после настоящего OAuth использовать

```json
{"projectID":"p","agentRules":[{"action":"echo_echo","resource":"*","effect":"deny"}]}
```

Инструмент не рекламируется. Принудительное предложение вызова контролируемой моделью не достигает MCP и не получает успешный результат. Проверить завершённый отказ, сохранение соединения и credential. В продолжении для соответствующего tool_call_id ожидается JSON-строка с непустым error без успешных блоков content. После idle история содержит блок {"type":"tool","id":"MODEL_CALL_ID","name":"echo_echo","state":{"input":{"message":"OWN_DENY_MARKER"},"status":"error","error":"NONEMPTY_ERROR"}} и финальный assistant. Формат и текст непустого error не фиксируются.

**RC05. Безопасность и закрытие**

Проверить отсутствие секретов в HTTP, SSE /api/event и диагностике, неизменность входов. При закрытии положительного профиля сравнить close, допустим только DELETE S2. Прежний M2 close до 10 с, exit 0 и EOF. Фактический профиль моста исчезает до уборки тестом.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/mcp-auth:tests/mcp-refresh:tests/mcp-ws-call:tests/mcp-ws-list python3 -m unittest discover -s tests/mcp-reconnect -p 'test_*.py' -v
```

## Дополнение о сохранении гарантий M3 и M4

Сохранить все проверки v1.1. Добавить два независимых защитных контроля в tests/mcp-reconnect/. Исходные три положительных случая не изменять.

**RC01.I.** После подтверждённых OAuth и tools/list создать Session A и принять её prompt. Собственный модельный HTTP-сервер фиксирует запрос A и удерживает ответ, не отправляя SSE-содержимое или завершение. Создать Session B и принять её prompt. Пока A удерживается, дождаться запроса B, вернуть обычный ответ без инструментов и подтвердить завершение B прежними публичными операциями. Только затем освободить ответ A и штатно завершить её. Обе Session используют отдельные ID/item и различимые тексты. Контроль ограничен прежним watchdog. Искусственный sleep не заменяет подтверждение запроса.

**RC04.I.** В отдельном профиле вызвать восстановление после утраты S1. Сервер выдаёт S2 в ответе initialize, принимает initialized, затем фиксирует tools/list и удерживает его ответ. После этого вызвать публичный HTTP

```text
POST /experimental/m2/command
Authorization: Bearer TOKEN
Content-Type: application/json
```

```json
{"id":"interrupt-recovery","op":"session.interrupt","sessionID":"OWN_SESSION","awaitSettlement":true}
```

Ожидаемый ответ

```json
{"id":"interrupt-recovery","ok":true,"result":{"interrupted":true}}
```

**RC05.I.** Сервер остаётся доступным и сразу отвечает на DELETE. До успешного ответа interrupt наблюдается DELETE S2 с правильными Mcp-Session-Id и Bearer. Удержанный tools/list тест не освобождает для достижения этого результата. DELETE S1 отсутствует. Повторный tools/call не исполняется, успешный результат отменённого item отсутствует. Свежая публичная история после settlement отражает прерывание, а не успешное завершение. Новый обычный prompt подтверждает работоспособность продукта. Затем штатный close и прежние проверки cleanup ≤10 с.

Эти контроли проверяют сохранение гарантий независимости и отмены. Они не добавляют утверждений о выполнении Original.

## RC01.I. Уточнение v1.3

Только в профиле независимости явно добавить **`--max-active-sessions 2`**. После подтверждённого удержанного запроса модели A выполнить создание новой Session B, затем её prompt. Оба HTTP-запроса должны успешно завершиться в прежних пределах. Запрос B должен достигнуть модели, получить ответ и завершиться, пока A остаётся удержанной. Проверить завершение B по публичной истории с её собственными ID и текстом. Затем освободить A и проверить её завершение.

Создание обеих Session заранее не заменяет эту последовательность. Остальные проверки и сроки v1.2 неизменны.
