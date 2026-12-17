# Реализация M5.15.r.client-websocket.call v1.0

Псевдоним 6-016.client-websocket.call. Текущий результат ограничен этим ID. Продуктовое дерево rust/target/seq-refactor-worktree, ветка epic-six.

**WC01.** Зависимости M5.15.r000, M4 и WL01–WL05 приняты. Н 2.3.2 в specs/evidence/rust-m5/6-016.client-websocket.call/reference.json охватывает три Session на одном WebSocket, success, isError и JSON-RPC error, metadata Session, результат в продолжении и V2 history. Новый Original не нужен.

**WC02.** Реальный attached-инструмент вызывается из Native Agent через действующую двухпроцессную архитектуру. Передать исходные arguments, Session metadata и progress token. Сопоставить ответ по JSON-RPC ID и вернуть результат исходному модельному call ID. Использовать настоящий зарегистрированный обработчик, без подмены каталожным или локальным результатом. Реализация общая, без тестовых значений. Внешнюю схему Agent не менять.

У serve сейчас есть каталог и задача владельца сокета в mcp_client_ws.rs. Для нативного вызова нужен приватный двусторонний обмен с адресацией соединения, ограниченным каналом и корреляцией. Обработать транспортные сообщения в serve::route и agent/execution.rs до публичных событий, не блокировать основной цикл при ожидании ответа. В agent/logical.rs отличать опубликованное имя от встроенного read, применять Gate и сохранять tool message с исходным tool_call_id через существующий путь фиксации.

**WC03.** Сохранить точные результаты и нормализацию публичного задания. V2 HTTP history отражает фактическое исполнение, assistant с finish "tool-calls" и корректным состоянием инструмента, затем assistant с finish "stop". Не создавать фиктивное успешное состояние для ошибки. Нативная история и продолжение сохраняют исходный модельный call ID. В tui_api.rs учесть проекцию и reconcile_history с проверкой согласованности, не обходить проверку имеющихся текстовых сообщений.

**WC04.** Перед dispatch обязательна авторизация действия с полным опубликованным именем инструмента, ресурс "*". Каталожная видимость не заменяет проверки исполнения. Deny не допускает WebSocket-вызова. Сохранить Basic-auth, Origin, Location и прежние гарантии закрытия. Pending cancellation, reconnect и stacking не квалифицируются этим результатом.

**WC05.** Изменять только rust/cli/src/. Тесты пишет независимый исполнитель. Координатор повторит WL, затронутые M4 и HTTP/stdio регрессии, клиент, плагин и TUI. Публичные args/result не выводить в служебные диагностические события. Выполнить cargo fmt --all в продуктовом rust. Остальные проверки запускает координатор. При первой ошибке сообщить до исправлений.

## Публичный контракт M5.15.r.client-websocket.call v1.0

Псевдоним 6-016.client-websocket.call.

**WC01. Настройка.** Новые файлы только rust/e2e/tests/mcp-ws-call/. Использовать публичные профиль, авторизацию, завершение и ожидание active из [WL01–WL05 v1.1](rust-m5-mcp-ws-list-tester-v1.1.md). Сохранить запрет execute, разрешение tui_open_terminal, --max-steps 2 и синтетическую модель. Разрешено импортировать собственный неизменённый публичный драйвер из tests/mcp-ws-list/.

Raw-клиент публикует open_terminal с description «Open a terminal» и схемой

```json
{"type":"object","properties":{"message":{"type":"string"}},"required":["message"]}
```

**WC02. Три raw-вызова.** На одном разрешённом WebSocket последовательно создать три уникальные Session, item и модельных call ID. Модель вызывает tui_open_terminal с {"message":VALUE}.

| VALUE | Ответ клиента | Результат |
|---|---|---|
| WS_SUCCESS | text «Opened: WS_SUCCESS» | Успех |
| WS_ISERROR | text «fixture client failure», isError:true | Ошибка исполнения |
| WS_PROTOCOL_ERROR | JSON-RPC error с code -32000 и message «fixture protocol failure» | Ошибка исполнения |

Каждый tools/call имеет params.name "open_terminal", точные arguments и _meta["ai.opencode/sessionID"], равный созданной Session. _meta.progressToken присутствует и имеет тип string или number. Конкретные номера не фиксировать. Ответ копирует JSON-RPC ID по значению и типу. Не смешивать его с модельным call ID.

Продолжение модели содержит ровно один tool result с исходным модельным tool_call_id. Для успеха content равен «Opened: WS_SUCCESS». Для ошибок content представляет собой компактную JSON-строку

```json
{"error":{"type":"tool.execution","message":"MESSAGE"},"content":[]}
```

Значения MESSAGE в указанном порядке

```text
fixture client failure
MCP tool "open_terminal" on client "tui" failed: fixture protocol failure
```

Затем модель отвечает FINISHED_VALUE с finish_reason "stop".

**WC03. История V2.** После подтверждения idle читать Basic GET /api/session/{sid}/message?order=asc&limit=100, обязательный HTTP 200. В data проверить

- Одно сообщение type "assistant" с finish "tool-calls" и элементом content типа tool, исходным модельным id, именем tui_open_terminal и точным state.input.
- Для успеха state.status "completed" и state.content [{"type":"text","text":"Opened: WS_SUCCESS"}].
- Для ошибок state.status "error" и state.error {"type":"tool.execution","message":"MESSAGE"}.
- Следующий assistant имеет finish "stop" и текст FINISHED_VALUE.

Не сравнивать случайные ID, timestamps или полную служебную metadata. Между Session соблюдать порядок завершения WL.

**WC04. Неизменённый клиент и deny.** Через предоставленный OPENCODE_TEST_CLIENT_MCP с прежним SHA выполнить success и isError. Публичный handler(args, ctx) записывает полученные args и ctx.sessionID. Они должны совпасть с запросом и Session. Для isError вернуть соответствующий result либо бросить Error("fixture client failure"). Ошибку JSON-RPC проверяет raw-клиент.

Отдельный свежий профиль запрещает tui_open_terminal на "*". Синтетическая модель предлагает этот вызов. WebSocket не получает tools/call, handler не выполняется, успешный результат отсутствует. В отрицательном профиле инструмент не рекламируется. Контролируемая модель намеренно предлагает его имя, несмотря на отсутствие схемы. Ошибка или отказ в продолжении допустимы. Успешный результат запрещён. До вызова подтвердить handshake/list, сохранить подключение без close/error в течение пробы. После неё штатно закрыть соединение и получить нормальный ответ закрытия. Для неизменённого клиента при deny проверить, что счётчик handler остался нулевым. Не ослаблять permission ради прохождения.

**WC05. Завершение.** Сохранить WL cleanup, штатный EOF stdin Bun runner, exit 0 и неизменность предоставленного клиентского файла. Из rust/e2e выполнить

```text
python3 -m unittest discover -s tests/mcp-ws-call -p 'test_*.py' -v
```

Не добавлять вызовы внешних действий, timeout, cancellation или reconnect.
