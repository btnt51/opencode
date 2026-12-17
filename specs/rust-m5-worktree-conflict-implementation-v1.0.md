# Реализация M5.18.r05 v1.0

Зависимость по плану M5.18.r01 принята. DELETE и его ошибки в этой задаче не изменять.

**CF01–CF03.** Использовать контракт ниже и [четыре ответа](evidence/rust-m5/6-040/reference.json) 2.3.2, SHA-256 `13c84ef5f3d4b7e499be05856a3ddfce11b834fd8525b3c6edd64c73b786f3d7`. К на ревизии `0cb1d0f04eade50562487292f53f5146cb07734d` в packages/core/src/worktree.ts, packages/core/src/git.ts и packages/core/test/worktree.test.ts:365–405,516–571. Не запускать новый Original. Занятость main в SOURCE не мешает detached checkout. `null`, `false` и отсутствие поля различаются. Новые целевые каталоги и регистрации при отказах отсутствуют.

**CF04. Адресность и безопасность.** Не перезаписывать занятые назначения и refs, не сбрасывать SOURCE. Выбор суффикса общий, не привязан к `task`. Сохранять M4 для канонических путей, назначения и общего Git-каталога. Git запускается аргументами без shell. Ref после разделителя не становится опцией. Не вводить `--force` или очистку соседних каталогов.

**CF05. Доставка.** Только `rust/cli/src/` в продуктовом дереве. Сервис жив после всех запросов. Native close сохраняет действующий предел 10 с, exit 0 и cleanup до внешней уборки. Повторить новые публичные проверки и неизменённые r01/r02. Тесты пишет отдельный тестировщик. Callback, DELETE, setup-команды и конкурентные гонки исключены.

## Публичный контракт M5.18.r05 v1.0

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
