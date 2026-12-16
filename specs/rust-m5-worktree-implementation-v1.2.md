# Реализация 6-018 v1.2

Менять только необходимые файлы в rust/target/seq-refactor-worktree/rust/cli/src/. Сохранить чужие изменения. Не трогать тесты, задания и настройки. Для поддержки управления дочерним процессом Git дополнительно разрешены rust/cli/Cargo.toml, rust/Cargo.lock в том же продукте. Включить только process у прежней версии Tokio. Для обновления lock допустим cargo metadata --format-version 1 --offline --filter-platform aarch64-unknown-linux-gnu в rust/ с выводом в /dev/null. В остальном только редактирование и rustfmt изменённых файлов. Проверки, запуск, Git-операции и коммиты у координатора.

Rust владеет репозиторием, сохранённым перечнем и выполнением Git. HTTP только передаёт операцию. Переиспользовать M3 project/location (session_control.rs), SQLite Rust и применимые ограничения процессов и путей M4. Доступ только к проекту сервера и известному исходному checkout. Защитить исходник, не перезаписывать занятые цели. Не обходить включённый filesystem-policy. Использовать аргументы процесса Git без интерпретации shell. Сохранить работу вне Git.

К. git show 0cb1d0f04eade50562487292f53f5146cb07734d, packages/schema/src/worktree.ts, protocol/src/groups/worktree.ts, core/src/worktree.ts, core/src/worktree/{git,strategies,directory}.ts, core/src/git.ts:1416, server/src/handlers/worktree.ts. Git worktree add --detach -- TARGET REF. Отдельно в r02–05 остаются diff, callbacks, расширенная очистка и коллизии. Новый Original не нужен.

## Публичный контракт 6-018 / M5.18.r01 v1.2

**W01.** В отдельном временном каталоге создать одноразовый Git-репозиторий ROOT. Локальная синтетическая identity без изменения глобальных настроек. Сначала коммит A с файлом sample.txt и содержимым `A\n`, ветка baseline-a на A. Затем коммит B с `B\n` на main. Чистое исходное дерево, без remotes. Сохранить SHA обоих коммитов и исходные ссылки. Выбрать независимый путь PARENT внутри временного каталога. Перед первым POST существует только его родитель. Сам PARENT отсутствует.

**W02.** Запустить сервер в новом профиле HOME и XDG с OPENCODE_RUST_HTTP_TOKEN из 32–128 букв/цифр. Пути абсолютные, provider на собственном loopback. Не вызывать модель. Дождаться JSON event=ready с url до 70 с.

```text
$OPENCODE_RUST_BIN serve --db ABS_DB --directory ROOT --base-url LOOPBACK_URL --model fixture-unused --bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST --port 0 --timeout-ms 15000 --max-steps 1 --tool-policy none --tui-compat on
```

Запросы к /api/* используют Basic base64(opencode:TOKEN). GET /api/location с URL-кодированным location[directory]=ROOT возвращает {directory:ROOT,project:{id:SHA_A,directory:ROOT,canonical:ROOT}}. Использовать фактический project.id из ответа. GET /api/worktree?projectID=ID проекта сначала возвращает [{directory:ROOT}].

**W03.** Последовательно отправить POST /api/worktree с подставленными ID и путями

```json
{"projectID":"ID","from":"ROOT","directory":"PARENT","name":"selected-a","branch":"baseline-a"}
{"projectID":"ID","directory":"PARENT","name":"default-head"}
```

Первый POST создаёт PARENT и selected-a. Перед вторым POST родитель уже существует и содержит первое дерево, а default-head ещё отсутствует. Оба ответа HTTP 200 и прямой объект с единственным полем directory, равным каноническому PARENT/name. В первом новом дереве HEAD=A и текст A с LF, во втором HEAD=B и текст B с LF. У обоих HEAD отсоединён (git symbolic-ref --quiet HEAD возвращает 1), рабочее дерево чистое, общий каталог Git тот же. Git worktree list исходного репозитория подтверждает пути и SHA. Исходный HEAD, main и все ветки неизменны. Публичный GET возвращает массив из корня и двух записей {directory, strategy:"git"} без привязки к порядку.

**W04.** Это подтверждено одним запуском OpenCode 2.3.2. Допустимо прочесть обезличенный результат `specs/evidence/rust-m5/6-018/reference.json`. Имена временных путей и SHA коммитов относятся к конкретному запуску. Здесь нет пользовательских стратегий, start scripts, конфликтов, diff, callbacks, случайных имён и выбора родителя по умолчанию.

**W05.** Завершить Rust через POST /experimental/m2/command с Bearer TOKEN и {"id":"close","op":"close"}. Подтвердить успех, exit 0 и отсутствие дочерних процессов до 10 с. Созданные деревья сохраняются. После проверки в finally убрать только собственные тестовые деревья и каталог, в том числе при неуспехе. Продуктовый DELETE здесь не проверяется. Original завершился после SIGTERM с кодом 143, самостоятельное завершение всех потомков Original не доказано.

Для прежних сессий разрешать ID проекта на основании их каталога. Не присваивать прежнюю заглушку всем Git-проектам, не переписывать историю и события. При фильтрации учитывать фактический проект каждой сессии.

### W02. Сессии проекта и совместимость

Полученный из /api/location идентификатор P также относится к сессиям проекта. В свежем профиле до создания деревьев открыть GET /api/event с тем же Basic и Accept text/event-stream. Проверить 200, тип потока и дождаться server.connected. Выполнить POST /api/session с JSON

```json
{"id":"ses_wt_identity","title":"Worktree identity","location":{"directory":"ROOT"}}
```

Ответ 200 и data с id, projectID=P, location.directory=ROOT. Одноимённое событие session.created содержит data.sessionID, data.projectID=P и data.location.directory=ROOT. Дополнительные поля допустимы. В SSE поле data содержит JSON, сообщение завершается пустой строкой, комментарии игнорируются. Обрабатывать фрагменты и несколько событий, сопоставлять по типу и ID сессии.

GET /api/session?project=P возвращает в data эту сессию ровно один раз. В списке другого проекта её нет. Повторить проверку после двух созданий деревьев.

Отдельный профиль на собственном временном Git. Запустить OPENCODE_PREVIOUS_RUST_BIN с SHA-256 `f79efbc287728a0eb675b82983dca5a9c8b2effd72b7d775c3ac000e25241e60` с теми же аргументами и новой БД. Через публичный HTTP создать ses_wt_legacy в ROOT, прочитать по ID, штатно закрыть прежний процесс. Открыть новой сборкой тот же ROOT и БД. Подтвердить сохранение ID, расположения и содержимого по GET /api/session/ses_wt_legacy и однократное присутствие в GET /api/session и GET /api/session?project=P с согласованным projectID=P. Для проверки нельзя читать или менять SQL.

### Уточнение W02 к v1.2

Для отрицательного фильтра создать отдельный одноразовый Git-репозиторий и получить SHA корневого коммита через Git. Убедиться, что он отличается от P. Использовать только этот ID в запросе GET /api/session?project=OTHER_ID, ожидается пустой data. Каталог другого проекта не передавать серверу и не запрашивать через /api/location.

Для проверки прежнего профиля оба процесса используют один и тот же legacy_ROOT и одну БД. У каждого независимого теста свои ROOT и SHA. После повторного открытия проверять ID именно корневого коммита legacy_ROOT. Тот же session ID и исходный title обязательны при чтении по ID и в обоих списках. Прежний процесс должен завершиться до повторного открытия. Проверять успешный close, exit 0 и отсутствие детей каждого процесса в пределах 10 секунд. Ошибка завершения считается ошибкой теста даже при последующей принудительной уборке.

Тип события находится в JSON поля SSE data. Пример сообщения

```text
data: {"type":"session.created","data":{"sessionID":"ses_wt_identity","projectID":"P","location":{"directory":"ROOT"}}}

```

Использовать type, data.sessionID, data.projectID и data.location.directory этого JSON. Событие server.connected также определяется по type в JSON. Отдельная строка event: не требуется.
