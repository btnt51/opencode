# Реализация M5.16.r04 v1.1 для 6-050

Зависимости M4, M5.15, авторизация MCP и вызов инструмента приняты. Один результат — восстановление авторизованного legacy HTTP MCP после утраты серверной сессии без дублирования регистрации или исполнения. Изменять только rust/cli/src/** и необходимые сопряжения rust/bridge-host/**. Проверки отдельно выполняют тестер и координатор.

**RC01.** Linux ARM64. Один процесс продукта, один разрешённый OAuth/MCP endpoint и синтетическая модель на loopback. Доверенные внешние CONFIG и POLICY, настоящий вход по прежним MA/MR. Использовать логический Agent по публичному контракту, --permission-config с явным разрешением echo_echo на ресурсе *. Успешный OAuth не отменяет проверку разрешений. POLICY содержит {"enabled":true,"allow":["echo"]}, CONFIG отдельно разрешает echo через sandbox.network.mcp.allow.

**RC02.** После входа выполнить три случая публичного эталона в трёх новых Session. Первый вызов успешно использует S1. Затем управляемый сервер забывает S1, сохраняя URL, grant и слушатель. Второй tools/call с S1 получает 404 до исполнения. Клиент создаёт S2, получает каталог и один раз повторяет исходный вызов. DELETE S1 отсутствует. Третий вызов использует S2 без новой инициализации.

**RC03.** Сравнить весь порядок cases[].requests, аргументы, результаты и продолжения. Повтор сохраняет исходные arguments и meta["ai.opencode/sessionID"]. progressToken соответствует JSON-RPC ID каждого конкретного запроса. Между соединениями ID могут различаться. Ровно три фактических исполнения. Во всех шести запросах модели ровно одно объявление echo_echo. GET MCP и integration list/get сохраняют по одной соответствующей записи и прежний credential ID. Итог connected. Без нового входа или обновления токена.

**RC04.** В каждой Session модель получает результат правильного tool-call, затем выдаёт соответствующий FINISHED_*. Публичная история сохраняет вызов, результат и завершение. Отдельный профиль с OAuth и agentRules deny для echo_echo исключает исполнение даже при принудительном предложении вызова моделью. Соединение и учётная запись сохраняются. Соблюдать M4 и запрет саморазрешения проекта.

**RC05.** Секреты остаются у Rust, без раскрытия через bridge, плагины, API, SSE или диагностику. Входы неизменны. При штатном закрытии положительного профиля отправить только DELETE действительной S2. Успешный ответ, exit 0, EOF и исчезновение реального профиля моста за прежние 10 с до внешней уборки.

Основания находятся в закреплённых mcp/{client,connection,index}.ts, тесте session expiry и наблюдении 2.3.2 в specs/evidence/rust-m5/6-050/. Не привязывать реализацию к идентификаторам или аргументам эталона. За границей остаются произвольный обрыв TCP, другие протоколы, выход и универсальное автоматическое восстановление. Повторить затронутые M4 и прежние проверки HTTP call и cancel.

Использовать существующий профиль serve --tool-policy read --permission-config PERMISSIONS --max-steps 4 в обеих ветках. Сохранить жёсткий предел и штатную политику последнего шага. Для каждого положительного примера ожидаются ровно два фактических запроса модели. Расширение поддерживаемых режимов serve не требуется. После отказа у инструмента остаются исходные имя, ID и аргументы. В продолжении и истории есть связанная ошибка, в публичной истории state.status равен error, state.error непустой. Следовать последовательности создания, допуска prompt и ожидания idle из публичного контракта ниже.

## Публичный контракт M5.16.r04 v1.1 для 6-050

Тестер отдельно проверяет этот сценарий на публичных интерфейсах.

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
