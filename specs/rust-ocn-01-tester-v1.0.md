# OCN-01 v1.0 · Публичная проверка

Сначала отправь план проверок координатору. Затем только новые Python black-box тесты в
`/home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/native-client-session/`.
Production-файлы не читать, не искать и не исследовать через introspection. Не импортировать repository test helpers. Не трогать чужие изменения. Не запускать тесты, их запускает координатор.

## Окружение

Координатор предоставляет OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_NATIVE_BIN. Отсутствие обязательного binary — ошибка setup. Python 3 standard library, временные HOME/XDG/config/db/project, уникальные ID, собственные процессы/порты, управляемый loopback OpenAI Chat Completions provider. Ограничить ожидания deadline, модель освобождать событием теста. Запуск из продуктового rust/ через `python3 -B -m unittest discover -s e2e/tests/native-client-session -p 'test_*.py'`.

```text
$OPENCODE_RUST_BIN serve --port 0 --db TMP/state.sqlite
--directory TMP/project --base-url http://127.0.0.1:PORT/v1
--model fixture --bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST
--tui-compat on --model-route openai-chat
--step-accounting logical --instructions v2 --instruction-config TMP/empty-dir
--permission-config TMP/permissions.json --tool-policy read --max-steps 4
```

Создать пустой каталог инструкций и permissions.json с {"projectID":"p","agentRules":[{"action":"read","resource":"*","effect":"ask"}]}. Для обычного текста заменить опции начиная с --model-route на --tool-policy none --max-steps 1. Задать OPENCODE_RUST_HTTP_TOKEN (40 случайных букв/цифр). Готовность из stdout JSON {"event":"ready","url":"http://127.0.0.1:..."}. HTTP Basic base64("opencode:"+token), клиенту передать OPENCODE_PASSWORD=token.

## Операции и критерии

POST /api/session с {"location":{"directory":"TMP/project"}} → {data:session}. POST /api/session/{S}/prompt с {text:"...",resume:true} → {data:admittedInput}. resume:false — только admission.

- **OCN01-WAIT**. POST /api/experimental/session/{S}/wait → пустой 204 после idle. Idle сразу, в том числе admit-only без запуска. Пока модель или разрешение удерживает выполнение, два ожидания одной сессии блокируются, idle другой независима. Отсоединение одного клиента не отменяет модель/другие ожидания. Ошибка провайдера и POST /api/session/{S}/interrupt освобождают wait с 204 без успешного исхода выполнения. Неизвестный S → 404 {"_tag":"SessionNotFoundError","sessionID":S,"message":"Session not found: "+S}. Нет/неверная авторизация →401.
- **OCN01-HISTORY**. GET /api/session/{S}/message?order=asc&limit=200 → 200 {data:[...],cursor:{...}}. Уникальный текстовый маркер и завершение сохранены при повторном чтении. В tool-сценарии модель выдаёт один read по опубликованной модели схеме для временного файла с маркером. Следующий запрос получает результат, модель возвращает финальный текст. История содержит завершённый инструментальный блок и финал без дублей.
- **OCN01-PERMISSION**. GET /api/event до prompt, SSE JSON type и data. Получить permission.asked с тем же S и Request{id,sessionID,action,resources}, сверить GET /api/session/{S}/permission → {data:[Request...]}. До разрешения нет результата read и продолжения. POST /api/session/{S}/permission/{P}/reply с {decision:"once"} →204, permission.replied (data.sessionID,requestID,reply), чтение, завершение. Следующий ask без автоматического разрешения. Отдельно reject и interrupt во время ask без успешного чтения.
- **OCN01-NATIVE**. Неизменённый официальный opencode-native preview.9 plain и JSON run через --server (синтаксис из --help), код 0 и результат. Координатор отдельно проверяет реальный PTY, Esc, разрешение и повторное открытие. Поддержка descendants вне задачи.
