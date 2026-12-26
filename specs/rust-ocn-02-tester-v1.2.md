# OCN-02 v1.2 · Публичная проверка

Сначала отправь план проверок координатору и дождись ответа. Затем разрешены только новые Python unittest в /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/native-client-capabilities/. Python standard library, без чтения или поиска production, интроспекции и импорта test helpers. Не менять другие файлы. Проверки запускает координатор.

## Runtime

Обязательные абсолютные пути OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_NATIVE_BIN. Свой loopback HTTP provider, временные HOME, XDG, config, SQLite, проект. Чистое окружение без внешних credentials, OPENCODE_DISABLE_FREE_MODELS=1, OPENCODE_RUST_HTTP_TOKEN из 40 случайных букв и цифр. HTTP Basic opencode:<token>. URL из stdout ready JSON. Readiness deadline 90с, HTTP 15с. Закрывать свои процессы и соединения.

```text
$OPENCODE_RUST_BIN serve --port 0 --db TMP/state.sqlite
--directory TMP/project --base-url http://127.0.0.1:PORT/v1
--model fixture --bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST
--tui-compat on --model-route openai-chat
--step-accounting logical --instructions v2 --instruction-config TMP/empty-dir
--tool-policy none --max-steps 4
```

Создать пустой каталог инструкций. Для read заменить policy на read. GET /api/info, /api/model, /api/model/default, /api/provider, /api/provider/rust, /api/agent, /api/plugin. Без авторизации 401. Каталоги возвращают {location,data} кроме отсутствующего default.

## Приёмка

- OCN02-IDENTITY. В info {version,pid,urls,paths:{tmp}} версия равна выводу --version после префикса opencode-rust и пробела, PID и URL соответствуют серверу при обоих профилях. Подключить GET /api/event до создания Session, дождаться server.connected. POST /api/session с {"location":{"directory":"ABS_PROJECT"}}. Новое событие session.created имеет data.version равную info.version. Исторические версии не обновляются при чтении.
- OCN02-PROFILE. Без пользовательских providers list/default содержат одну и ту же полную модель fixture с providerID rust. Agent rust сохранён. Input/output ["text"]. None → tools false. Read → tools true, модель, провайдер и описание агента без text-only. Проверка metadata не предоставляет разрешения на чтение.
- OCN02-CATALOG. Для встроенной модели без types и с ?types=chat одна запись. Только ?types=image даёт [], ?types=image&types=chat одну запись. Отдельно в opencode.json задать providers.ocn с package @opencode/ai/providers/openai/chat, settings.baseURL на loopback и models {} либо {"local":{"capabilities":{"tools":true,"input":["text"],"output":["text"]}}}. При пустом настроенном каталоге список 200 с data:[], default 200 с location без ключа data. В заполненном каталоге ocn/local, полные объявления возможностей сохранены даже при none, default соответствует настроенной модели, без добавленной rust модели. Штатные free-модели при включении допустимы. Каталог не вызывает inference.
- OCN02-LOCATION. --locations-config FILE принимает {"version":1,"locations":[{"directory":"ABS_PROJECT","toolPolicy":"read","modelRoute":"openai-chat","model":"fixture-read"}]}. При верхнем none и модели fixture для стартовой директории tools true, модель fixture-read. Обратный override read → none даёт tools false.
- OCN02-PLUGINS. Без внешних плагинов /api/plugin до активации может вернуть 200 {location,data:[]}, но не обязан. Ограниченный startup deadline 90с опрос должен увидеть реальный встроенный opencode.skill с source.type=builtin и state.status=active. Публичные записи содержат source, features, state, при наличии id. Не фиксировать общее число или порядок. Нет служебных записей opencode.bridge.* и фиктивной plugin.ready. Не считать сам факт настройки providers признаком активации. Явно выбранный внешний плагин проверяет координатор отдельно.
- OCN02-COLD. Координатор запускает неизменённый native models через --server для трёх каталогов и измеряет время. Не требовать искусственного ускорения.

Запуск координатором из продуктового rust/ через python3 -B -m unittest discover -v -s e2e/tests/native-client-capabilities -p 'test_*.py'.

## Уточнения запуска

Готовность — строка stdout JSON {"event":"ready","url":"http://127.0.0.1:..."}, допускаются дополнительные ключи. Поле urls в info — массив адресов, pid — PID процесса serve. Event stream — SSE с JSON в строках data:, поля type и data. При создании сессии HTTP 200 и {"data":{"id":"...", ...}}, в session.created поле data.sessionID совпадает с этим id. Для штатного завершения POST /experimental/m2/command с Bearer <тот же token> и JSON {"id":"close","op":"close"}. Каталог проекта — ABS_PROJECT/opencode.json. Перезапуск предыдущей сборки и проверку исторической версии выполняет координатор.
