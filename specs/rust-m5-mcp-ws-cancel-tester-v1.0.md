# Публичный контракт M5.15.r.client-websocket.cancel-disconnect v1.0

Псевдоним 6-016.client-websocket.cancel-disconnect.

**WD01. Профиль.** Новые файлы только rust/e2e/tests/mcp-ws-cancel/. Использовать разрешённые профиль, схему инструмента, Basic-auth, handshake и порядок ожидания завершения [WL v1.1](rust-m5-mcp-ws-list-tester-v1.1.md) и [WC v1.1](rust-m5-mcp-ws-call-tester-v1.1.md). Разрешено импортировать собственные неизменённые публичные драйверы tests/mcp-ws-list/ и tests/mcp-ws-call/.

Два независимых свежих профиля, уникальные Session, item, model-call ID. Raw WebSocket действительно получает tools/call. Проверить arguments, _meta["ai.opencode/sessionID"] и progressToken по WC. Ответы связывать с конкретным соединением и JSON-RPC ID с сохранением типа.

**WD02. User interrupt и поздний ответ.** Модель вызывает tui_open_terminal с {"message":"WS_INTERRUPT"}. Удержать ответ до подтверждённого получения вызова. Basic POST /api/session/{sid}/interrupt с {} возвращает 200 и {"interrupted":true}.

Получить ровно одно входящее notifications/cancelled, JSON-RPC 2.0, без собственного ID. Поле params.requestId совпадает с удержанным запросом по значению и типу. Точный текст params.reason не фиксировать.

На Basic GET /api/event подтвердить session.execution.interrupted с нужной Session и reason "user", освобождение active и HTTP 200 истории. В V2 history соответствующий tool имеет state.status "error" и state.error

```json
{"type":"aborted","message":"Tool execution interrupted"}
```

Прерванный assistant имеет finish "error". Не требовать у него обычного finish "tool-calls".

Сохранить историю, затем на всё ещё открытом WebSocket отправить

```json
{"jsonrpc":"2.0","id":"ORIGINAL_ID","result":{"content":[{"type":"text","text":"LATE_WS_RESULT"}]}}
```

Повторная история неизменна. Нет второго терминального события, успешного результата или автоматического запроса модели. Следующий prompt той же Session получает исходный tool result с прежним модельным call ID и точным компактным content

```json
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
```

Модель завершает его текстом FINISHED_WS_INTERRUPT. Сокет остаётся исправным до штатной уборки.

**WD03. Полное отключение.** В свежем профиле удержать вызов с {"message":"WS_DISCONNECT"}. Выполнить close handshake 1000, затем закрыть клиентский TCP-сокет. Не оставлять его открытым.

Без дополнительного interrupt модель получает один ошибочный tool result

```json
{"error":{"type":"tool.execution","message":"MCP tool \"open_terminal\" on client \"tui\" failed: Connection closed"},"content":[]}
```

Это точный компактный JSON внутри строки content. В истории V2 assistant с finish "tool-calls", matching tool ID и input, state.status "error" с этой ошибкой. Затем assistant с finish "stop" и текстом FINISHED_WS_DISCONNECT. Active освобождён. Новый обычный prompt успешно завершается, инструмент больше не рекламируется. Нет replay или успешного результата удержанного вызова.

**WD04. Owner close.** После WD03 подключить свежий idle-клиент, подтвердить handshake/list. Через прежний публичный Native control отправить close. Клиент получает close 1012 с reason «location shut down». Продукт отвечает успешно и завершается exit 0 с cleanup за 10 с. Не заменять control сигналом или принудительной уборкой.

**WD05. Выполнение.** Читать события до завершения, соблюдать WL-барьер idle перед историей. HTTP 503 не принимать. Сохранить проверки настоящего временного профиля и процессов. Watchdog теста ограничивает ожидание, не создавая нового норматива Original. В продуктовом rust/e2e выполнить

```text
python3 -m unittest discover -s tests/mcp-ws-cancel -p 'test_*.py' -v
```

## Уточнение WD05

В каждом новом тесте задаётся собственный TMPDIR. После реального запуска и выполнения продукта до отправки close зафиксировать наличие созданного каталога TMPDIR/opencode-rust-bridge-*. Это обычный каталог без символической ссылки. Сохранить его точный путь. Остальные записи TMPDIR профилями не считать.

От отправки публичного Native close действует один общий срок 10 с для успешного ответа, exit 0 и исчезновения всех зафиксированных bridge-профилей. Проверять исчезновение до удаления TMPDIR или sandbox тестировщиком. Отдельные последовательные десятисекундные ожидания не складывать.

Достаточны проверка имени, типа каталога и его существования. Содержимое профиля не читать. Отсутствие зафиксированного профиля не засчитывать. Принудительная уборка после провала остаётся обязанностью теста и не засчитывается как cleanup продукта.
