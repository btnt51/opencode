# Реализация M5.15.r.client-websocket.cancel-disconnect v1.0

Псевдоним 6-016.client-websocket.cancel-disconnect. Текущий результат ограничен этим ID. Продуктовое дерево rust/target/seq-refactor-worktree, ветка epic-six.

**WD01.** Два независимых Н 2.3.2 в specs/evidence/rust-m5/6-016.client-websocket.cancel-disconnect/. В reference-pending.json подтверждены user interrupt, поздний результат и продолжение при открытом WebSocket. В reference-fresh.json — полное отключение с закрытием TCP, ошибочный результат и снятие инструмента. Первый опыт с оставленным TCP не является эталоном полного отключения или доказательством причины зависания. Новый Original не нужен.

**WD02.** Прервать вызов attached-инструмента публичным interrupt. Передать одно соответствующее уведомление notifications/cancelled, освободить ожидание, сохранить interrupted/user и нормализованный aborted result. Поздний ответ с прежним JSON-RPC ID не меняет историю, не завершает вызов повторно и не вызывает продолжение. Следующий prompt той же Session успешно выполняется.

Сейчас agent/client_mcp.rs освобождает локальный pending при отмене, но в serve ожидает ответ задача dispatch и остаётся запись в pending у владельца сокета mcp_client_ws.rs. Провести идентификатор отмены через приватный транспорт, очистить оба состояния. В agent/logical.rs сохранить фактическое время для прерванного инструмента вместе с единственной записью об отмене, учесть её в tui_api.rs без ослабления сверки остальных историй. Данные reference-pending.json также показывают у прерванного assistant ошибку {"type":"aborted","message":"Step interrupted"}.

**WD03.** При нормальном WebSocket close с последующим закрытием TCP завершить ожидающий вызов точной ошибкой Connection closed в обёртке attached-клиента. Вернуть её модели, закончить Session обычным финальным ответом и удалить инструмент. Не подменять disconnect пользовательским interrupt.

**WD04.** Native control close при idle attached-соединении закрывает его кодом 1012, reason «location shut down», завершает процессы и cleanup. Сохраняется M2A-07 до 10 с для close/EOF. Измерения Original 238/404 мс не норматив. У /groups/1 нет отдельного общего срока. Не переносить HTTP/stdio числа.

**WD05.** Изменять только rust/cli/src/. Сохранить M4, Basic, Origin, Location и прежние схемы Agent. Общая корреляция привязана к соединению и ID, без тестовых значений. Тесты пишет другой исполнитель. Координатор повторит неизменённого клиента и все восемь ранее принятых операций на том же кандидате. Reconnect, stacking и дополнительные ошибки транспорта исключены. Выполнить только cargo fmt --all из рабочего каталога /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust. При первой неуспешной проверке остановиться и сообщить координатору. Остальные проверки выполнит координатор.

## Публичный контракт M5.15.r.client-websocket.cancel-disconnect v1.0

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
