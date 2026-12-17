# Реализация M5.15.r.client-websocket.connect-list v1.0

Псевдоним 6-016.client-websocket.connect-list. Текущий результат ограничен этим ID. Продуктовое дерево rust/target/seq-refactor-worktree, ветка epic-six.

**WL01.** Зависимости M5.15.r000 и M4 приняты. Н 2.3.2 по specs/evidence/rust-m5/6-016.client-websocket.connect-list/reference.json подтверждает upgrade 101, handshake/list, инструмент только при открытом соединении, отсутствие attached-записи в /api/mcp, 401 без credentials, 403 при запрещённом Origin. Новый Original не нужен.

**WL02.** Реализовать входящий WebSocket /api/experimental/client-mcp в существующем serve --tui-compat on. Подключившаяся сторона размещает MCP-сервер. OpenCode отправляет initialize/list. Состояние ограничено выбранной Location и временем жизни сокета. Сохранить Basic-auth API, проверку Origin, permission-config и ограничения Location. Пустой allowlist запуска configured servers не запрещает авторизованный attach. Это не разрешает запуск local-команд или исходящие подключения. Не добавлять auth bypass.

**WL03–04.** Передавать каталог нативному Agent в двухпроцессной архитектуре, без изменения внешней схемы Agent и без второго TS backend. Общий JSON-RPC handshake/list с сохранением значения и типа ID, версия 2025-11-25. Инструмент публикуется как <client>_<tool>, удаляется после закрытия. /api/mcp продолжает перечислять configured servers. Проверки через raw WebSocket и неизменённый connectClientMcp. Не зашивать каталог. Ориентиры в 0cb1d0f04eade50562487292f53f5146cb07734d — packages/server/src/handlers/mcp.ts, packages/core/src/{tool,mcp/index}.ts, packages/client/src/mcp.ts.

**WL05.** Изменять только rust/cli/src/, rust/cli/Cargo.toml и rust/Cargo.lock относительно продукта. Координатор получил в кеш tokio-tungstenite = { version = "=0.29.0", default-features = false, features = ["handshake"] }. При необходимости включить sink у futures-util. Обновить lock точечно офлайн, выполнить cargo fmt --all. При первой ошибке сообщить координатору до правок. Координатор запускает проверки и регрессии HTTP/stdio/M4. Тесты пишет отдельный исполнитель. Ticket, reconnect, stacking, tool call и pending cancellation исключены. Наблюдавшиеся времена не задают нового deadline.

## Публичный контракт M5.15.r.client-websocket.connect-list v1.0

Псевдоним 6-016.client-websocket.connect-list.

**WL01. Настройка.** Только rust/e2e/tests/mcp-ws-list/. Координатор предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_CLIENT_MCP. Последний файл неизменён, SHA-256 c6c2eb2f43e2f3c7e73c06e82adaf3459d20f44e38c4829e0b35959f751f270f.

Приватные HOME/XDG/TMPDIR, ROOT, БД и синтетическая модель на loopback. INSTRUCTIONS — существующий пустой каталог. ROOT содержит opencode.json с {"mcp":{"servers":{}}}. Внешняя POLICY содержит {"enabled":true,"allow":[]}. Внешний файл PERMISSIONS

```json
{"projectID":"p","agentRules":[
  {"action":"execute","resource":"*","effect":"deny"},
  {"action":"tui_open_terminal","resource":"*","effect":"allow"}
]}
```

Задать синтетический OPENCODE_RUST_HTTP_TOKEN из 32–128 допустимых ASCII-символов. Команда

```text
BIN serve --port 0 --db ABS_DB --directory ABS_ROOT --base-url LOOPBACK_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy read --max-steps 2 --permission-config ABS_PERMISSIONS --mcp-policy ABS_POLICY --step-accounting logical --instructions v2 --instruction-config ABS_INSTRUCTIONS
```

За 70 с дождаться события {"event":"ready","url":"HTTP_BASE"}. Дополнительные поля допустимы.

**WL02. Raw WebSocket.** Подключиться к

```text
ws://HOST:PORT/api/experimental/client-mcp?location%5Bdirectory%5D=ENCODED_ROOT&name=tui
```

Авторизация upgrade и остальных /api/* — Basic base64(opencode:TOKEN). Без Authorization ожидается 401. С правильной авторизацией и Origin https://untrusted.invalid ожидается 403. У обоих нет MCP-handshake.

Разрешённое подключение без Origin даёт 101. Один JSON-RPC объект на текстовый кадр. Сервер посылает initialize с protocolVersion "2025-11-25". Ответить с тем же ID и типом

```json
{"jsonrpc":"2.0","id":"COPIED_ID","result":{
  "protocolVersion":"2025-11-25","capabilities":{"tools":{}},
  "serverInfo":{"name":"tui","version":"1.0.0"}
}}
```

После notifications/initialized на tools/list ответить

```json
{"jsonrpc":"2.0","id":"COPIED_ID","result":{"tools":[{
  "name":"open_terminal","description":"Open a terminal","inputSchema":{"type":"object"}
}]}}
```

Не требовать буквальных номеров ID или версии Original в clientInfo.

**WL03. Видимость и время жизни.** Через публичные HTTP POST /api/session с location.directory и /api/session/{sid}/prompt с text и resume:true с уникальными идентификаторами получить запросы синтетической модели до attach, при attach и после закрытия. Модель всегда отвечает финальным текстом без вызовов. При attach имеется точная схема

```json
{"name":"tui_open_terminal","description":"Open a terminal","parameters":{"type":"object"},"strict":false}
```

До и после её нет. Клиенту разрешено ограниченное ожидание публикации с новыми пробными Session. Обработчик сервера не обязан ждать регистрации. Закрыть WebSocket кодом 1000, проверить нормальный ответ закрытия. Во всех трёх состояниях Basic GET /api/mcp?location[directory]=ROOT возвращает data:[].

**WL04. Неизменённый клиент.** Отдельно повторить видимость до, при и после подключения через публичный API предоставленного модуля в Bun.

```ts
const { connectClientMcp } = await import(process.env.OPENCODE_TEST_CLIENT_MCP!)
let calls = 0
const connection = connectClientMcp({
  url: base, name: "tui", directory: root, headers: { authorization },
  tools: [{ name: "open_terminal", description: "Open a terminal",
    inputSchema: { type: "object" },
    handler: () => { calls++
      return { content: [] }
    }
  }]
})
// После проверки регистрации
await connection.close()
```

Итог calls===0. SHA файла до и после совпадает. Реализацию модуля не читать.

**WL05. Завершение.** Штатно закрыть продукт через Bearer POST /experimental/m2/command с {"id":"close","op":"close"}. Проверить ok:true, result:null, exit 0 и cleanup за 10 с. Принудительная уборка не засчитывается. В rust/e2e выполнить

```text
python3 -m unittest discover -s tests/mcp-ws-list -p 'test_*.py' -v
```

Не добавлять ticket, reconnect, вызов инструмента или отмену pending call.
