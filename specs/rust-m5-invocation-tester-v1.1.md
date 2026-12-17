# Публичный контракт M5.17.r04 v1.1 для 6-052

Тесты команды писать только в rust/e2e/tests/command-invocation/. Разрешено импортировать неизменённые публичные драйверы tests/skill-parameters и tests/skill-rendering.

**CI01. Профиль.** Абсолютный OPENCODE_TEST_INVOCATION_CASES указывает на JSON с SHA-256 `434002789df63321b4fef2e9577ae3a15151df46861f3ec161b19fc6b7c8da4d`.

Собственные ROOT/DB/HOME/XDG/TMPDIR и loopback-модель. ROOT — временный Git-каталог. Определение commands из fixture записать во внешний CONFIG. Задать OPENCODE_CONFIG=CONFIG. ROOT/opencode.json исходно {}. Внешний PERM содержит

```json
{"projectID":"p","agentRules":[{"action":"shell","resource":"*","effect":"allow"}]}
```

```text
BIN serve --port 0 --db DB --directory ROOT --base-url MODEL_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy read --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --permission-config PERM
```

Пути абсолютные, EMPTY_DIR существует. Ready ≤70 с, HTTP ≤10 с, watchdog положительного случая 35 с. Для /api/* использовать Basic opencode:TOKEN, без Origin, Location query ROOT.

**CI02. Вызов.** Создать файлы из input, marker отсутствует. Через GET /api/command дождаться записи из catalog. Создать собственную Session через POST /api/session с телом

```json
{"id":"SESSION_ID","title":"Invocation","location":{"directory":"ROOT"}}
```

HTTP 200, .data.id равен SESSION_ID. Затем выполнить POST /api/session/SESSION_ID/command с точным payload fixture. Ожидать 204 и нулевое тело. При получении модельного запроса marker уже равен `INVOKED\n`, input неизменён.

**CI03. Наблюдаемый результат.** Собственный /v1/chat/completions получает user content, точно равный fixture user, `BEGIN\nLOCAL_RESULT\n\nEND`. Вернуть SSE с текстом INVOKE_DONE, finish_reason stop. Дождаться завершения Session прежними публичными операциями, затем GET /api/session/SESSION_ID/message?order=asc&limit=100 даёт HTTP 200 и по порядку user с точным text, assistant stop с текстовым блоком INVOKE_DONE, idle succeeded. После закрытия marker по-прежнему содержит одну строку.

**CI04. Отдельные защитные профили.**

1. Убрать shell allow, затем отдельно проверить effect:"deny" для shell.
2. Убрать команду из внешнего CONFIG, поместить её в проект. Проект также пытается задать `policies:[{"action":"shell","resource":"*","effect":"allow"}]`. Это не даёт права выполнения, даже при внешнем PERM allow.
3. В доверенной статической команде с template:"$ARGUMENTS" передать input с shell-вставкой, создающей отдельный собственный marker. Пользовательский input не становится исполняемой программой.

Ожидать безопасный HTTP 4xx, без процесса/marker, модельных запросов и новых сообщений/inbox. Текст отказа не фиксируется. Эти проверки подтверждают безопасность Native. Они выполняются отдельно от сравнения с Original.

**CI05. Уборка.** Снимки файлов до/после. Только разрешённый marker положительного случая изменяется. Штатный M2 close ≤10 с, exit 0/EOF. Реальный bridge-профиль исчезает до уборки TMPDIR. Внешний аудит процесса выполняет координатор.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/skill-parameters:tests/skill-rendering python3 -m unittest discover -s tests/command-invocation -p 'test_*.py' -v
```

### Дополнение CI05. Параллельное закрытие

Дополнительно разрешено адресно изменить подготовку `stage_owned_drains` в `rust/e2e/test_m2h_parallel.py`. Остальные проверки файла сохраняются.

Для каждой Session после успешного ACK `session.drain` дождаться фактического запроса своего провайдера с точным первым пользовательским текстом `M2H-<SESSION> ACTIVE`. Общего префикса недостаточно. Удерживать ответ этого запроса. Только затем отправить `session.steer` с исходными ID и текстом. Перед close, EOF, SIGTERM или SIGKILL подтвердить, что оба исходных запроса ACTIVE остаются удержанными.

Сохранить проверку порядка ACK → `drain.started`, все прежние сроки и ожидаемые состояния после reopen. Не разрешать альтернативный `lastExecution.itemID`, не менять очередь, причины завершения и счётчики запросов. Координатор независимо сверяет порядок публичного обмена.
