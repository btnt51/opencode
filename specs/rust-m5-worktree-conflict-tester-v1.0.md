# Публичный контракт M5.18.r05 v1.0

Новые тесты только `rust/e2e/tests/worktree-conflict/`. Можно переиспользовать неизменённый публичный драйвер worktree-create. DELETE не использовать.

**CF01. Собственная фикстура и запуск.** Создать disposable SOURCE на main с коммитом A и `sample.txt="A\n"`, затем записать `staged\n`, выполнить Git add и записать `working\n`. Проверить `MM sample.txt`. Создать detached KEEP с собственным untracked-файлом. PARTIAL содержит каталоги `task`, `task-2`. FULL содержит `task`, `task-2`…`task-10`. Каждый содержит собственный контрольный файл.

Пути абсолютные. Git без remotes/hooks/пользовательских настроек. Отдельные HOME/XDG/TMPDIR, DB и loopback-провайдер.

```text
BIN serve --db ABS_DB --directory SOURCE --base-url LOOPBACK_URL --model fixture-unused --bun BUN --host HOST --port 0 --timeout-ms 15000 --max-steps 1 --tool-policy none --tui-compat on
```

`OPENCODE_RUST_HTTP_TOKEN` состоит из 32–128 букв/цифр. Ready с URL до 70 с, HTTP timeout 10 с. Для `/api/*` использовать Basic `opencode:TOKEN`, без Origin. Запросов модели быть не должно. Получить `P=project.id` из `/api/location?location[directory]=SOURCE`.

**CF02. Успех.** POST `/api/worktree`

```json
{"projectID":"P","from":"SOURCE","directory":"PARTIAL","name":"task","branch":"main"}
```

Ожидать 200 и ровно `{"directory":"PARTIAL/task-3"}`. У нового каталога HEAD=A, `git symbolic-ref --quiet HEAD` возвращает 1, status пустой, файл равен `A\n`. GET `/api/worktree?projectID=P` содержит ровно SOURCE без `strategy` и новое дерево со `strategy:"git"`. Порядок произвольный, KEEP отсутствует.

**CF03. Три отказа.** Повторить POST с параметрами из таблицы.

| directory / name / branch | HTTP | Полный JSON ответа |
|---|---:|---|
| FULL / task / main | 400 | `{"_tag":"WorktreeError","name":"WorktreeError","data":{"message":"Worktree destination already exists: FULL/task-10","forceRequired":null}}` |
| INVALID / missing / missing-fixture-ref | 400 | `{"_tag":"WorktreeError","name":"WorktreeError","data":{"message":"fatal: invalid reference: missing-fixture-ref","forceRequired":false}}` |
| INVALID / option / --no-checkout | 400 | `{"_tag":"WorktreeError","name":"WorktreeError","data":{"message":"fatal: invalid reference: --no-checkout","forceRequired":false}}` |

Остальные поля запроса — P и `from:SOURCE`. Подставить абсолютный FULL в сообщение. Сравнивать все поля, типы и строки. Порядок ключей несущественен. После отказов отсутствуют `FULL/task-11`, `INVALID/missing`, `INVALID/option` и новые Git-регистрации. Inventory неизменен. Существование самого INVALID допустимо.

**CF04. Сохранность.** Снимки перед запросами, после каждого запроса и после close должны подтверждать неизменность SOURCE/KEEP. Сравнивать HEAD, refs, symbolic HEAD, байты индексов, status, набор и хеши файлов. Сохраняются все занятые каталоги и контрольные файлы. После CF02 также проверить неизменность созданного дерева при трёх отказах. Использовать собственные пути и контрольные байты, не фиксировать SHA коммита из чужого запуска.

**CF05. Завершение.** До штатного close сервис остаётся жив и отвечает. Native close по [W05 r01](rust-m5-worktree-tester-v1.1.md) требует ответа и exit 0 в общем пределе 10 с. Реально созданный bridge-профиль исчезает до уборки TMPDIR. Преждевременный выход отклоняется. Успешное дерево CF02 сохраняется после остановки. Убрать его только внешней уборкой собственного sandbox.

Из `rust/e2e`

```text
python3 -m unittest discover -s tests/worktree-conflict -p 'test_*.py' -v
```
