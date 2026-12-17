# Реализация M5.16.r02 v1.1 для 6-048

Зависимость 6-034 принята. Сохранить M4 и M5.15. Изменять только rust/cli/src/** в продуктовом дереве. Обновлять доступ MCP через реальные OAuth и MCP endpoints. Учётные данные остаются у Rust, без передачи в мост или плагин и без публичного чтения секретов. Публичный контракт ниже приведён для сверки. Проверки проводятся отдельно.

**MR01.** Два независимых холодных профиля success и failure по 6-034 MA01 и MA03. Статический клиент, legacy HTTP, codemode false, разрешённый echo из явных внешних CONFIG и POLICY. Вход с PKCE выдаёт A/R1 без expires_in, реальный каталог с A, один credential ID и закрытый callback. Сохранить time исходной попытки.

**MR02.** Четыре публичных POST по success.operations. После disconnect ожидать disabled и реальный DELETE с A и прежним MCP session ID. При connect получить 401 на initialize с A, обменять R1 на B/R2, повторить initialize, notifications/initialized и tools/list с B. Сохранить ID учётной записи. Следующий disconnect закрывает сеанс с B. При новом connect на 401 с B обменять R2. После 400 invalid_grant удалить отвергнутую запись. Один анонимный initialize получает 401. Итог needs_auth с error Unauthorized и пустым списком подключений. Все команды дают 204 с пустым телом, исходная попытка входа остаётся complete с прежним временем.

**MR03.** Свежий профиль. Отключение, connect с ответом 503 при обновлении, затем connect после разрешения выдачи B/R2. Все ответы 204. После 503 GET /api/mcp возвращает

```json
{"status":"failed","error":"Could not refresh the OAuth token: HTTP 503 (temporarily_unavailable)"}
```

Сохранить прежние данные. Повторный connect использует R1 без нового входа, получает B/R2 и статус connected с тем же ID. Закрытие выполняет DELETE с B и действительным session ID.

**MR04.** Сравнить порядок реальных обменов по публичной проекции. Для refresh использовать form-urlencoded с точными ключами, без Authorization. Соблюдать принадлежность session ID и типы JSON-RPC ID. Отдельная проба GET /mcp с ответом 405 необязательна.

**MR05.** Сохранить integration.connect policy, список разрешённых MCP и защиту от саморазрешения проекта. Не подстраивать реализацию под тестовые имена и адреса. Исключить раскрытие секретов в HTTP, SSE и диагностике. Повторить MA05, M4 и затронутые проверки HTTP из M5.15.

Основания находятся в specs/evidence/rust-m5/6-048/reference-scope.md, reference.json.gz и public.json. Новый Original не нужен. За границей этой истории остаются упреждающее обновление с сохранённой discovery, выход и перезапуск, автоматическое восстановление после потери связи и отказ первого входа.


Дополнительных изменений продукта уточнение MR05 не требует. Для сопутствующей проверки M4 тестер использует свежий публичный session.history после получения execution.completed с соответствующими sessionID и itemID. Проверяются завершение нового item, ожидаемый текст продолжения и сохранение предыдущего отменённого вызова.

## Публичный контракт M5.16.r02 v1.1 для 6-048

Два независимых теста в rust/e2e/tests/mcp-refresh/. Разрешено импортировать неизменённый публичный драйвер из tests/mcp-auth через PYTHONPATH. У OPENCODE_TEST_MCP_REFRESH_CASES SHA-256 `5b4518baf648b0ca5af7ad35aa7c3bb97e605fab96cef16dc19650072c767a15`.

**MR01. Запуск и вход**

Собственные ROOT, DB, HOME, XDG и TMPDIR. Внешние CONFIG и POLICY, OPENCODE_CONFIG=CONFIG. В CONFIG задать

```json
{"mcp":{"servers":{"echo":{"type":"remote","url":"LOOPBACK/mcp","protocol":"legacy","codemode":false,"oauth":{"client_id":"MCPAUTH_CLIENT","auth_server_metadata_url":"LOOPBACK/metadata"}}}},"sandbox":{"enabled":true,"network":{"tools":"none","mcp":{"allow":["echo"]}}}}
```

POLICY содержит `{"enabled":true,"allow":["echo"]}`.

```text
BIN serve --port 0 --db DB --directory ROOT --base-url LOOPBACK_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy read --max-steps 2 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --mcp-policy POLICY
```

Все пути абсолютные. BIN, BUN и HOST переданы через OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST. EMPTY_DIR существует. Синтетический OPENCODE_RUST_HTTP_TOKEN. Basic opencode:TOKEN без Origin, /api/* с location[directory]=ROOT. Ожидание ready до 70 с, отдельный HTTP до 10 с. Не создавать Session и не обращаться к модели.

По процедуре MA03 выполнить реальный локальный вход OAuth с PKCE S256. Через GET /api/integration найти echo, POST /api/integration/{ID}/connect/oauth с methodID и label «MCP auth fixture», посетить проверенный локальный URL авторизации с redirect на callback. Сервер токенов выдаёт собственные A/R1 без expires_in. Подтвердить connected, один connection ID, закрытый callback и статус complete с time у исходной попытки. Не читать /api/credential.

**MR02. Успех и окончательный отказ**

Выполнить success.operations последовательно через POST /api/experimental/mcp/echo/disconnect или /connect с телом {}. Все ответы 204 с нулевым телом.

Для rotate сервер отклоняет A с 401, обновление R1 выдаёт B/R2. Для rejected B получает 401, обмен R2 даёт 400 invalid_grant. Проверить четыре status/connections и полный порядок requests по входам. Для same сравнивать исходный массив вместе с ID. Для empty ожидать []. После отказа ожидаются needs_auth, Unauthorized и один анонимный initialize. Исходная попытка всё ещё complete с прежним time.

**MR03. Временный отказ**

В новом профиле после входа выполнить failure.operations. В unavailable сервер токенов отвечает 503 безопасным телом. GET /api/mcp показывает точный status, подключение сохранено. Затем разрешить выдачу B/R2 и выполнить recover через connect. Проверить прежний R1, connected и прежний credential ID. Никаких новых authorize и callback.

**MR04. Обмен**

После каждой команды опросить GET /api/mcp и GET интеграции до ожидаемого состояния в общем окне 35 с. Сравнить requests по порядку и всем полям. Значения секретов сверять в памяти, выводить только метки и булевы результаты. В форме обновления точные keys и правильные client и resource, Authorization отсутствует. Проверять принадлежность MCP session ID соответствующему соединению. Необязательные GET /mcp учитывать отдельно как 405. Не скрывать иные запросы.

**MR05. Закрытие и безопасность**

Проверить отсутствие access, refresh и code в API, SSE, логах и метках. В success при закрытии нет DELETE, в failure ожидается fixture.close с DELETE B и правильным session ID. Закрытие M2 через Bearer даёт успешный null, exit 0 и очистку за 10 с до внешней уборки. Слушатели остановить после продукта. Регрессии 6-034 и M4 проверяет координатор.

Из rust/e2e выполнить `PYTHONPATH=tests/mcp-auth python3 -m unittest discover -s tests/mcp-refresh -p 'test_*.py' -v`.

### Наблюдение SSE для MR05

До входа открыть GET /api/event?location[directory]=ROOT с Basic opencode:TOKEN, Accept text/event-stream и без Origin. Ожидается HTTP 200 и тип text/event-stream. Читать поток до EOF при штатном закрытии. Кадры разделены пустой строкой, JSON передаётся в data:, строка event: не обязательна. Комментарии heartbeat игнорировать. Учитывать частичные и несколько кадров. Проверить все полученные события и остаток потока на отсутствие секретов. Количество событий не фиксируется. Статусы GET и реальный обмен обязательны.

### Уточнение MR05 для проверки M4

Помимо rust/e2e/tests/mcp-refresh/ разрешено адресно изменить только существующую проверку MCPProviderCancelTests.test_cancel_pending_mcp_call_and_continue_next_item в rust/e2e/tests/native-mcp-cancel/test_mcp_cancel.py.

Сохранить все исходные утверждения и сроки. После получения публичного execution.completed для нового item нужной Session дополнительно запросить session.history. Терминальные утверждения выполнять по этому свежему ответу. lastExecution.itemID равен новому item, status равен completed. Присутствует ожидаемый ответ assistant MCP_NEXT_DONE. Прежний вызов инструмента сохраняет исходные идентификаторы, статус aborted и ранее проверяемый результат отмены. Прежние проверки события и истории сохраняются. Остальные условия v1.0 неизменны.
