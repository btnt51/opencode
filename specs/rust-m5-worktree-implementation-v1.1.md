# Реализация 6-018 v1.1

Менять только необходимые файлы в rust/target/seq-refactor-worktree/rust/cli/src/. Сохранить чужие изменения. Не трогать тесты, задания и настройки. Для поддержки управления дочерним процессом Git дополнительно разрешены rust/cli/Cargo.toml, rust/Cargo.lock в том же продукте. Включить только process у прежней версии Tokio. Для обновления lock допустим cargo metadata --format-version 1 --offline --filter-platform aarch64-unknown-linux-gnu в rust/ с выводом в /dev/null. В остальном только редактирование и rustfmt изменённых файлов. Проверки, запуск, Git-операции и коммиты у координатора.

Rust владеет репозиторием, сохранённым перечнем и выполнением Git. HTTP только передаёт операцию. Переиспользовать M3 project/location (session_control.rs), SQLite Rust и применимые ограничения процессов и путей M4. Доступ только к проекту сервера и известному исходному checkout. Защитить исходник, не перезаписывать занятые цели. Не обходить включённый filesystem-policy. Использовать аргументы процесса Git без интерпретации shell. Сохранить работу вне Git.

К. git show 0cb1d0f04eade50562487292f53f5146cb07734d, packages/schema/src/worktree.ts, protocol/src/groups/worktree.ts, core/src/worktree.ts, core/src/worktree/{git,strategies,directory}.ts, core/src/git.ts:1416, server/src/handlers/worktree.ts. Git worktree add --detach -- TARGET REF. Отдельно в r02–05 остаются diff, callbacks, расширенная очистка и коллизии. Новый Original не нужен.

## Публичный контракт 6-018 / M5.18.r01 v1.1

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

**W04.** Это подтверждено одним запуском OpenCode 2.3.2. Допустимо прочесть обезличенный результат `specs/evidence/rust-m5/6-018/reference.json`. Имена временных путей и SHA коммитов относятся к конкретному запуску. Здесь нет пользовательских стратегий, start scripts, конфликтов, diff, callbacks, перезапуска, случайных имён и выбора родителя по умолчанию.

**W05.** Завершить Rust через POST /experimental/m2/command с Bearer TOKEN и {"id":"close","op":"close"}. Подтвердить успех, exit 0 и отсутствие дочерних процессов до 10 с. Созданные деревья сохраняются. После проверки в finally убрать только собственные тестовые деревья и каталог, в том числе при неуспехе. Продуктовый DELETE здесь не проверяется. Original завершился после SIGTERM с кодом 143, самостоятельное завершение всех потомков Original не доказано.
