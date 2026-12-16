# Реализация 6-019 v1.0

В продукте rust/target/seq-refactor-worktree проверить принятые механизмы M3. Достаточно статической сверки маршрута session.create без placement, локального read и истории. Если публичный контракт уже выполняется, правок не требуется. При выявленном дефекте изменять исключительно rust/cli/src/ с rustfmt затронутых файлов. Не менять тесты, задания и настройки. Сохранить чужие изменения. Ничего не запускать, проверки выполняет координатор.

Основания — specs/evidence/rust-m3-session-location/{act,reference}.json и rust-m3-location-host/{act,reference}.json, 2.3.2 packages/schema/src/location.ts и packages/core/src/session/execution.ts. Не добавлять фиктивный workspaceID или null. Повторный запуск Original не нужен. Координатор отдельно повторяет прежнее испытание M3 с другим каталогом и повторным открытием.

## Публичный контракт 6-019 / M5.19.r01 v1.0

**L01.** Создать изолированные HOME и XDG, свежую БД, единственный каталог ROOT с marker.txt из байтов `IMPLICIT_LOCAL_MARKER\n`. Отдельный JSON-файл разрешений

```json
{"projectID":"owned-local","agentRules":[{"action":"read","resource":"marker.txt","effect":"allow"}]}
```

Установить синтетический OPENCODE_RUST_HTTP_TOKEN из 32–128 букв/цифр. Пути абсолютные. Запуск без TUI и манифеста размещений

```text
$OPENCODE_RUST_BIN serve --db ABS_DB --directory ROOT --base-url PROVIDER_URL --model fixture-local --bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST --port 0 --step-accounting logical --max-steps 2 --tool-policy read --permission-config ABS_PERMISSION
```

**L02.** Получить url в строке ready за 70 секунд. Все операции через POST /experimental/m2/command с Bearer TOKEN и Content-Type application/json. HTTP 200 и {id,ok:true,result} с тем же id. Сначала

```json
{"id":"create","op":"session.create","sessionID":"s_local"}
{"id":"prompt","op":"session.prompt","sessionID":"s_local","itemID":"i_local","text":"read marker.txt"}
```

В result первого sessionID=s_local, второго sessionID=s_local и itemID=i_local. Поля location и workspaceID на входе отсутствуют.

Собственный HTTP-провайдер на loopback принимает /chat/completions относительно PROVIDER_URL. Первый ответ 200 text/event-stream

```text
data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"read-local-1","type":"function","function":{"name":"read","arguments":"{\"path\":\"marker.txt\"}"}}]},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}

data: [DONE]

```

Во втором запросе должно быть сообщение role=tool с tool_call_id=read-local-1 и content

```text
Read file marker.txt, lines 1-1
1: IMPLICIT_LOCAL_MARKER
```

После его проверки ответить

```text
data: {"choices":[{"index":0,"delta":{"content":"LOCAL_OK"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]

```

**L03.** Дождаться session.awaitIdle с id=idle и sessionID=s_local за 30 с (result null), затем session.history с id=history и тем же sessionID. У результата sessionID=s_local, location.directory=ROOT без ключа workspaceID, пустой inbox. У user сообщения itemID=i_local. Ровно один результат read с tool_call_id=read-local-1, isError=false, output с type=file, name=marker.txt, content=`IMPLICIT_LOCAL_MARKER\n`, encoding=utf8, mime=text/plain и URI файла. Последнее сообщение assistant содержит LOCAL_OK. У lastExecution itemID=i_local, status=completed, reason=null, steps=2. Дополнительные поля допустимы. Всего два запроса модели, файл неизменен.

**L04.** Завершить {"id":"close","op":"close"}, result null, exit 0 и отсутствие детей за 10 секунд. Остановить провайдер и убрать временный профиль. Явное размещение, move, restart, отказ и кластеризация вне этой проверки.

### Уточнение L03

Проверяемые поля истории для примера ROOT=/tmp/owned-local

```json
{"id":"history","ok":true,"result":{
  "sessionID":"s_local","location":{"directory":"/tmp/owned-local"},"inbox":[],
  "messages":[
    {"role":"user","itemID":"i_local","content":"read marker.txt"},
    {"role":"assistant","content":"","tool_calls":[{"id":"read-local-1","type":"function","function":{"name":"read","arguments":"{\"path\":\"marker.txt\"}"}}]},
    {"role":"tool","name":"read","tool_call_id":"read-local-1","isError":false,
     "content":"Read file marker.txt, lines 1-1\n1: IMPLICIT_LOCAL_MARKER",
     "output":{"type":"file","uri":"file:///tmp/owned-local/marker.txt","name":"marker.txt","content":"IMPLICIT_LOCAL_MARKER\n","encoding":"utf8","mime":"text/plain"}},
    {"role":"assistant","content":"LOCAL_OK"}
  ],
  "lastExecution":{"itemID":"i_local","status":"completed","reason":null,"steps":2}
}}
```

В file URL использовать фактический абсолютный путь с экранированием. В запросе модели проверить верхнеуровневый messages[] и поля role, tool_call_id, content сообщения tool. У content сообщения нет завершающего LF, байты в output.content включают последний LF. Поля output и isError относятся к истории. Ответ prompt подтверждает приём {sessionID:"s_local",itemID:"i_local"}. Итог проверять после awaitIdle.
