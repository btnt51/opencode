# Публичный контракт M5.16.r04 v1.0 для 6-050

Тесты только в rust/e2e/tests/mcp-reconnect/. Разрешено повторно использовать неизменённые публичные драйверы tests/mcp-auth и tests/mcp-refresh.

**RC01. Запуск**

Абсолютный OPENCODE_TEST_MCP_RECONNECT_CASES указывает на публичный JSON, SHA-256 `e4a9b5d38941b305137a68f4aad9851d51bd5888f3e6789e106f72697c12f5ef`. Переменные OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST задают исполняемые файлы и HOST.

Отдельные ROOT, DB, HOME, XDG и TMPDIR. Доверенные внешние OPENCODE_CONFIG и POLICY, локальный OAuth вход MA03 и синтетическая модель. В CONFIG задать разрешённый legacy remote echo с codemode=false и sandbox.network.mcp.allow=["echo"]. Статический OAuth-клиент, собственные локальные metadata, authorize, token и /mcp по профилю 6-034. POLICY содержит `{"enabled":true,"allow":["echo"]}`. PERMISSIONS содержит

```json
{"projectID":"p","agentRules":[{"action":"echo_echo","resource":"*","effect":"allow"}]}
```

```text
BIN serve --port 0 --db DB --directory ROOT --base-url MODEL_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy auto --max-steps 2 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --mcp-policy POLICY --permission-config PERMISSIONS
```

Пути абсолютные, EMPTY_DIR существует. Ready до 70 с, отдельный HTTP до 10 с. Клиентский тайм-аут исполнения 35 с ограничивает тест. Для /api/* использовать Basic opencode:TOKEN без Origin с location[directory]=ROOT.

**RC02. Потеря сессии**

Создать три свежие Session через POST /api/session с собственными ID, title и location.directory=ROOT. Передавать cases[].prompt через V2 POST prompt. Модель выдаёт указанные call_id, name, arguments, затем finish. После первого успешного случая контролируемый сервер забывает S1. Следующий вызов с S1 получает HTTP 404 до исполнения. Сравнить последовательность нового initialize, initialized, list и повторного вызова с S2. DELETE для S1 не допускается. Третий случай использует S2.

**RC03. Сопоставление**

Сверить все публичные requests, executions и результаты. Ровно три исполнения. Повтор сохраняет arguments и Session ID в params._meta["ai.opencode/sessionID"]. progressToken равен JSON-RPC ID соответствующего запроса. Различать соединения. Во всех шести фактических запросах модели ровно одно объявление echo_echo. Повторные GET /api/mcp, /api/integration и /api/integration/{ID} показывают единственные соответствующие записи, прежний credential ID и connected. Нет новых authorize или token запросов. Пробу GET /mcp с ответом 405 учитывать отдельно.

**RC04. Завершение и запрет**

После каждого prompt дождаться публичного завершения исполнения и idle. Затем читать V2 /api/session/{sid}/message?order=asc&limit=100. Вызов и результат связаны правильным tool-call, финальный assistant содержит точный cases[].finish.

В отдельном свежем профиле после настоящего OAuth использовать

```json
{"projectID":"p","agentRules":[{"action":"echo_echo","resource":"*","effect":"deny"}]}
```

Инструмент не рекламируется. Принудительное предложение вызова контролируемой моделью не достигает MCP и не получает успешный результат. Проверить завершённый отказ, сохранение соединения и credential. Текст отказа не фиксируется.

**RC05. Безопасность и закрытие**

Проверить отсутствие секретов в HTTP, SSE /api/event и диагностике, неизменность входов. При закрытии положительного профиля сравнить close, допустим только DELETE S2. Прежний M2 close до 10 с, exit 0 и EOF. Фактический профиль моста исчезает до уборки тестом.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/mcp-auth:tests/mcp-refresh python3 -m unittest discover -s tests/mcp-reconnect -p 'test_*.py' -v
```
