# OCN-03 v1.1 · Публичный контракт

Сначала отправь план и дождись ответа. Только новые Python unittest в /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/native-client-coding/. Python standard library. Не искать и не читать production, не импортировать test helpers, без introspection. Тебе разрешена статическая проверка AST своих тестов. Все запуски проводит координатор.

## Окружение

Требуются абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_NATIVE_BIN. Свои HOME/XDG/empty-dir, конфиги, БД вне Git-проекта, loopback provider, без credentials. Временный Git-репозиторий с локальным коммитом. OPENCODE_DISABLE_FREE_MODELS=1, OPENCODE_RUST_HTTP_TOKEN из 40 случайных букв/цифр. Basic opencode:<token>. stdout ready {"event":"ready","url":"..."} ≤90с. HTTP и settlement ≤15с, штатное завершение ≤10с. Контролируемые deadline, SSE heartbeat, cleanup всегда. Для остановки POST /experimental/m2/command с Bearer token и {"id":"close","op":"close"}.

```text
$OPENCODE_RUST_BIN serve --port 0 --db TMP/state.sqlite
--directory TMP/project --base-url http://127.0.0.1:PORT/v1 --model fixture
--bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST --tui-compat coding
--model-route openai-chat --step-accounting logical --instructions v2
--instruction-config TMP/empty-dir --tool-policy coding --permission-config TMP/permissions.json
--max-steps 4 --snapshots true
```

permissions.json содержит {"projectID":"ocn3","agentRules":[{"action":"*","resource":"*","effect":"ask"}]}. При необходимости отдельные allow/deny/ask.

POST /api/session с {"location":{"directory":"ABS_PROJECT"}} →200 {data:session}. Пути ниже относительно /api/session/{S}. POST /prompt с {text,resume:true} →200. GET /message?order=asc&limit=200 →{data:[...],cursor:{...}}. GET /permission, POST /permission/{P}/reply {decision:"once" либо "reject"} →204. POST /interrupt, POST /api/experimental/session/{S}/wait →204 после settlement. GET /api/event — SSE JSON {type,data}, дождаться server.connected до prompt. Модель /v1/chat/completions, SSE tool_calls с уникальным id, arguments JSON string, [DONE].

## Матрица

- OCN03-PROFILE. Ожидаются read/write/edit/shell. Глобальный deny shell скрывает его и блокирует навязанный вызов. Старый --tui-compat on + coding, coding без permission-config или с --filesystem-policy/--shell-network-policy/--formatter-config → INVALID_ARGUMENTS до готовности и эффектов. Обычные none/read прежние.
- OCN03-FLOW. Отслеживаемый value.txt содержит old и LF. Первый prompt SEARCH, shell {command:"grep -n '^old$' value.txt",workdir:ABS_PROJECT,timeout:5000}, stdout 1:old с LF, затем SEARCH_DONE. В той же Session CHANGE, read {path:"value.txt"} → "Read file value.txt, lines 1-1\n1: old", edit {path:"value.txt",oldString:"old",newString:"new"} → "Edited value.txt (1 replacement)", shell с проверкой новых байтов и выводом CHECK_OK с LF, затем CODING_DONE. Проверить реальные байты, модельные результаты по call IDs, не более 4 шагов на prompt. У shell строка JSON {stdout:"CHECK_OK\n",stderr:"",exit:0,signal:null,timedOut:false,cancelled:false,truncated:false}.
- OCN03-PERMISSION. До once нет эффекта и продолжения. Отказ edit сохраняет old. Reject и interrupt при запросе, прерывание активного ограниченного shell не создают отложенный маркер, запрос снят, позднее решение отклоняется. Новый ввод работает.
- OCN03-CLIENT. События session.tool.input.started (name), input.ended (text JSON аргументов), called (input, executed boolean), success (content) или failed (error) с data.sessionID, assistantMessageID, id. Допускаются progress/delta. В assistant.content истории и после restart отдельные {type:"tool",id,name,state,time}. state.input, status completed с content либо error с error. Сверить с событиями и моделью. В success shell и state metadata {exit:0,truncated:false,status:"completed"}. CLI, PTY и Esc проверяет координатор.
- OCN03-REVERT. U2 — ID CHANGE. POST /revert/stage {messageID:U2,files:false} →200 {data:{messageID:U2,files:[],snapshot?}}. GET сессии data.revert совпадает, включая restart. Байты и история сохранены. DELETE /revert отменяет, POST /revert/commit обрезает от U2 включительно. Оба снимают revert, повторно пустые 204. События session.revert.staged {sessionID,revert}, cleared {sessionID}, committed {sessionID,to:U2}. Новый валидный prompt автоматически подтверждает границу, модель видит поиск и новый ввод без хвоста CHANGE. Некорректный prompt 400 ничего не меняет. Revert malformed 400, SessionNotFoundError/MessageNotFoundError 404, SessionBusyError 409, auth 401.
- OCN03-FILES. При файлах true и omitted stage восстанавливает old, files содержит {file:"value.txt",status:"modified",additions:1,deletions:1,patch:STRING с -new/+old}. Clear возвращает new, commit сохраняет old. Перезапуск при staging, сторонний изменённый файл, режимы, HEAD/index неизменны. Без snapshots оба варианта →501 {_tag:"UnsupportedFilesError",code:"UNSUPPORTED_FILES",message:NONEMPTY} без эффекта или staged. Files false работает.

Запуск из rust/ посредством python3 -B -m unittest discover -v -s e2e/tests/native-client-coding -p 'test_*.py'.

## Допустимые значения опций для OCN03-PROFILE

Каждый флаг проверяется отдельно с абсолютным путём к существующему файлу. Подставить порт своего тестового слушателя вместо 12345 и абсолютные пути вместо ABS_*.

| Флаг | JSON |
|---|---|
| --filesystem-policy | `{"enabled":true}` |
| --shell-network-policy | `{"allow":[{"host":"10.77.0.1","ports":[12345],"private":true}]}` |
| --formatter-config | `{"formatter":{".fmt":{"command":["/usr/bin/python3","ABS_OWNED_SCRIPT","upper","$FILE"],"extensions":[".fmt"],"environment":{"FMT_LOG":"ABS_OWNED_LOG"},"disabled":false}}}` |

Скрипт при запуске пишет маркер в FMT_LOG. Ожидается завершение с кодом 2 без ready, обращений к провайдеру, запуска форматирования и побочных эффектов. Обращаться к указанному адресу сети не требуется.

Для отдельного варианта с запретом shell подходит `{"projectID":"ocn3-deny","agentRules":[{"action":"shell","resource":"*","effect":"deny"}]}`. Ожидаются read/write/edit, недоступность shell при навязанном вызове, отсутствие маркера и работа следующего запроса.

## Формы ответов и запуск v1.1

Для успешных сценариев без ручного подтверждения в отдельной БД использовать `{"projectID":"ocn3-flow","agentRules":[{"action":"*","resource":"*","effect":"allow"}]}`. Для разрешений использовать ask. Поток событий также использует Basic. В потоке OpenAI Chat перед [DONE] передать finish_reason со значением tool_calls либо stop.

POST /interrupt без тела возвращает 200 с `{"interrupted":true}` при прерывании активной операции. У известной неактивной сессии значение false. Пустой ответ 204 на POST /api/experimental/session/{S}/wait означает завершение ожидания. GET /permission возвращает data с массивом запросов, у каждого есть id, sessionID, action и resources.

В истории сообщения пользователя имеют `type:"user"` и text, у `type:"assistant"` инструменты вложены в content. У session.tool.called значение executed равно false для исполнения на стороне сервера. У session.tool.success и у состояния инструмента результат приходит в content как массив текстовых блоков. Результат shell внутри text декодируется в тот же JSON, что строка content у модельного сообщения с role=tool. Поле metadata расположено рядом с content. Неверный запрос `{"text":123,"resume":true}` возвращает 400.

У терминальных session.tool.success и session.tool.failed метка `durable.version=2` расположена на верхнем уровне события. В модели запрет shell даёт строку JSON `{"error":{"type":"tool.execution","message":"No tool named \"shell\" is currently available. Please use a tool from the available tool list."},"content":[]}`. В событии ошибки проверяется объект data.error. Успешные metadata shell в таком событии отсутствуют. При продолжении OpenAI Chat каждый следующий запрос содержит предыдущие сообщения.

## Границы профиля и отмены

Четыре доступных инструмента исчерпывают профиль coding. Если настроен тестовый MCP echo, модель не должна увидеть его инструкции или получить возможность выполнить echo_echo и execute через навязанный вызов. Для положительного контроля используйте отдельное разрешённое подключение. Для контроля в on/read используйте свой HTTP MCP по адресу http://127.0.0.1:PORT/mcp с protocol legacy, codemode=false, oauth=false и локальной политикой `{"enabled":true,"allow":["echo"]}` через --mcp-policy вне проекта. В одноразовом opencode.json задайте mcp.servers.echo с type=remote и URL слушателя. Проверить instructions при initialize, echo в tools/list и единственный настоящий tools/call в контрольном запуске. В coding без выполнения обоих навязанных имён сохраняется возможность следующего ввода.

При interrupt во время ожидания и во время shell требуется один session.tool.failed с прежними ID, executed=false, ошибкой aborted и непустым сообщением. У блока инструмента в истории должны сохраниться исходные аргументы и та же ошибка. Новый запрос должен дойти до модели и оставить успешный ответ. Не рассчитывать на неявное подтверждение отката в прежнем JSONL.

Варианты 404 для существующего формата ID проверяются с ses_ocn_missing и msg_ocn_missing. Для неизвестной сессии проверять тег SessionNotFoundError на маршрутах отката, сообщений и разрешений. Для GET самой Session достаточно кода 404.

Для проверки прав в FILES выставить 0644 до создания первого коммита и запустить сервер с umask 077. Режимы отслеживаемой правки и постороннего файла должны сохраниться на всех границах, в том числе после перезапуска при подготовленном откате.
