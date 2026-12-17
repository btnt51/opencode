# Публичный контракт M5.15.r.client-websocket.call v1.1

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

## Уточнение v1.1 к WC02–WC04

FINISHED_VALUE означает подстановку VALUE. Ожидаемые ответы — FINISHED_WS_SUCCESS, FINISHED_WS_ISERROR, FINISHED_WS_PROTOCOL_ERROR.

В отрицательном профиле инструмент не рекламируется. Контролируемая модель намеренно предлагает его. Соединение остаётся исправным, но tools/call не отправляется и handler не выполняется.

После завершения отрицательной пробы публичное чтение V2 history обязано вернуть 200 и согласованно отражать исходный предложенный инструмент и отказ, без успешного результата и без обозначения вызова как другого инструмента.

Точная строка отказа, конкретные значения времени и новый отдельный error envelope для deny не устанавливаются. Не переносить на deny точные сообщения трёх случаев WC02.

Сохранить прежний порядок проверки. Сначала подтверждается завершение через idle, затем читается история. Статус 503 не принимать и не скрывать повторными запросами.

## Уточнение проверки WC04

Допустимо передать наблюдающий подкласс настоящего WebSocket через публичный ClientMcpOptions.WebSocket. Он создаёт реальное соединение и передаёт send без изменения кадров. Может записывать события и наблюдать JSON-RPC. Это не требует чтения или изменения connectClientMcp.

В отрицательной пробе неизменённого клиента подтвердить upgrade, получение initialize и отправку соответствующего ответа, затем получение tools/list и отправку matching результата со схемой. Только после этого выполнить отрицательную модельную пробу. До её завершения нет событий close и error. Счётчик реального handler остаётся 0. Затем вызвать connection.close(), подать EOF stdin оболочки и проверить штатное завершение.

Для завершённого отказа дождаться ответа модели после ошибочного результата инструмента и подтверждения idle. В продолжении модели проверить исходный tool_call_id и ошибочный результат без успешного содержимого. V2 history возвращает 200. Сообщение assistant с finish "tool-calls" содержит тот же инструмент, ID и input, state.status "error" с соответствующей ошибкой. Следующий assistant имеет finish "stop" и финальный текст, заданный синтетической моделью. Точную строку отказа не фиксировать.
