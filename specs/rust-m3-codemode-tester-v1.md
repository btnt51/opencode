# 4-013, M3.12.r03.codemode.initial, публичная проверка v1

Сначала вернуть план. Ваша область записи только rust/e2e/tests/m3-codemode/ в /home/btnt51/ai/opencode/rust/target/continuation-worktree. Через публичные HTTP/JSONL, без чтения production, SQL или внутренней диагностики. Можно повторно использовать публичный тестовый SDK MCP fixture из e2e/tests/m3-mcp-guidance. Координатор запускает тесты приложения. Автор проверяет синтаксис. Другие исполнители работают в общей копии.

Операция: BIN agent --db DB --directory PROJECT --base-url http://127.0.0.1:PORT/v1 --model fixture-model --bun BUN --host BRIDGE_HOST --timeout-ms 10000 --tool-policy auto --max-steps 2 --step-accounting logical --instructions v2 --instruction-config CONFIG --permission-config PERMISSIONS. PROJECT/.git, CONFIG — пустой каталог. Синтетическая локальная модель, чистый env. JSONL запросы с уникальными id session.create, session.prompt {sessionID,itemID,text}, session.awaitIdle, session.history, close; до закрытия проверить ok и терминальный результат, коррелировать события. Переменные окружения такие же, как у m3-mcp-guidance.

PROJECT/opencode.json: {"mcp":{"servers":{"echo":{"type":"remote","url":"http://127.0.0.1:PORT/mcp","oauth":false,"codemode":true,"protocol":"legacy","timeout":{"startup":2000,"catalog":2000,"execution":2000}}}}}. PERMISSIONS: {"projectID":"p","agentRules":[{"action":"*","resource":"*","effect":"deny"},{"action":"execute","resource":"*","effect":"allow"},{"action":"echo_echo","resource":"*","effect":"allow"}]}. session.create.permissions позволяет запретить конкретное действие.

CM01/02. SDK fixture с настоящим echo и вторым безвредным инструментом. Каталог полного профиля в первом запросе перечисляет ровно echo; tools.echo.echo, обязательный message:string, описание из схемы и Promise<unknown>. До mcp_instructions. Перед инструкциями сервера указано Use tools from this server through `execute` under `tools["echo"]`. Посторонний инструмент недоступен.

CM03. Wire function execute; schema object, required string code, additionalProperties:false, без прямого echo_echo. Streamed tool_call_id call_codemode_013, code: const a=await tools.echo.echo({message:"CODE-MODE-A"}); const b=await tools.echo.echo({message:"CODE-MODE-B"}); return [a,b];. Два соответствующих HTTP tools/call в порядке A,B. Следующий запрос модели и адресная история содержат под этим ID строку ["Echo: CODE-MODE-A","Echo: CODE-MODE-B"]. Завершение completed.

CM04. Запрет echo по правилам агента и отдельно Session: отсутствие callable echo, отсутствие guidance; принудительные вызовы дают ноль обращений к MCP. Запрет execute при разрешённом echo: без execute/каталога/косвенного совета, прямой echo_echo работает. Принудительный execute запрещён. При plain ask reject текущий item interrupted, ноль вызовов MCP и повторных запросов модели, очередь разрешений пустая.

CM05. Ошибочный ввод, синтаксис, неизвестный инструмент, ответ MCP isError, JSON-RPC error и таймаут: не выдавать вымышленный успех, не повторять. Для проверки ограничений только безвредные обычные пробы доступности globals, например typeof process, никаких техник обхода. Бюджет интерпретатора/прерывание и закрытие соединений проверить с тайм-аутами.

CM06. Повторить успех в новой сессии. Добавить случай с реальным опубликованным Everything, запускаемым через OPENCODE_TEST_EVERYTHING_BIN и OPENCODE_TEST_NODE24 как в действующей публичной проверке. Изолировать ресурсы и обеспечить закрытие даже при сбое. Команда из nested rust/: python3 -m unittest discover -s e2e/tests/m3-codemode -p 'test_*.py' -v.

## Уточнение v1.1 • CM02, CM03, CM04, CM05, CM06

Полный блок каталога для тестового SDK-сервера перед mcp_instructions:

```text
# Code Mode

The tools listed below cannot be called directly: they only work as JavaScript inside the `execute` tool. Every other tool you have is a normal tool call: call it directly, never inside `execute`.

The catalog is complete. Do not guess tool names.

## Code Mode tools (call only inside `execute`)

- echo (1 tool)
  - tools.echo.echo({
  /** Message to echo */
  message: string,
}): Promise<unknown> // Return the message unchanged
```

Everything отличается описанием инструмента «Echoes back the input string». Оба сервера действительно возвращают «Echo: » перед сообщением, поэтому CM03 сохраняет ожидания v1. Использовать выданные оператором переменные, тест Everything отдельно запускается через unittest.

CM04/05/06. Проверить DELETE соответствующего MCP session ID после успеха, plain ask reject и прерывания. Во время задержанного вызова дождаться реального HTTP tools/call, затем отправить session.interrupt. Для прерывания вычисления сначала выполнить marker echo, который записывает/возвращает ответ, затем продолжительное вычисление; после ответа отправить session.interrupt. Проверять терминальный interrupted, отсутствие успешного результата и автоматического запроса модели, пустой список pending, окончание в пределах тайм-аута. Проверить не более 16 фактических MCP-вызовов на 17 запрошенных и предел в 65536 байт вывода UTF-8: наблюдаемый отказ либо явно обозначенное ограничение. Для проверок возможностей только безвредные операции и собственные локальные ресурсы.
