# Публичное тестирование 6-018 v1.1

Сначала отправить план. Менять только rust/target/seq-refactor-worktree/rust/e2e/tests/worktree-create/. Python stdlib, публичный HTTP и Git из PATH. Продуктовые файлы, внутренние данные и SQL не исследовать. Использовать собственные одноразовые репозитории. Запрещено подменять HTTP создание подготовительным git worktree add. Команду python3 -m unittest discover -s tests/worktree-create -p 'test_*.py' -v из продуктового rust/e2e запускает координатор.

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
