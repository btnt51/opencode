# Публичный контракт M5.18.r04 v1.2

Проверить публичное удаление одного выбранного worktree. Новые файлы только в `rust/e2e/tests/worktree-cleanup/`. Разрешено переиспользовать неизменённый публичный драйвер worktree-create.

**W01. Собственная фикстура.** Создать одноразовый SOURCE, main, один коммит, `sample.txt` с точными байтами `A\n`. Git без remotes/hooks и пользовательских настроек. Создать рядом detached KEEP обычным Git, добавить `KEEP/other.txt` с собственным содержимым. В существующем PARENT создать контрольный файл. Запустить отдельный собственный процесс ожидания как контроль постороннего процесса. Завершать его только своей уборкой. HOME/XDG/TMPDIR и DB выделенные.

**W02. Запуск и удаление.**

```text
BIN serve --db ABS_DB --directory SOURCE --base-url LOOPBACK_URL --model fixture-unused --bun BUN --host HOST --port 0 --timeout-ms 15000 --max-steps 1 --tool-policy none --tui-compat on
```

Использовать предоставленные абсолютные BIN/BUN/HOST. Задать `OPENCODE_RUST_HTTP_TOKEN` из 32–128 букв/цифр. Дождаться `{"event":"ready","url":"…"}` до 70 с. Все `/api/*` используют Basic `opencode:TOKEN`, без Origin. HTTP timeout 10 с. Loopback-провайдер не должен получить запросов модели.

Получить `project.id=P` из прямого ответа `GET /api/location?location[directory]=SOURCE`. Выполнить POST `/api/worktree`.

```json
{"projectID":"P","from":"SOURCE","directory":"PARENT","name":"owned"}
```

Ожидать 200 и прямой объект `{"directory":"OWNED"}`. Проверить существование чистого detached OWNED на HEAD SOURCE. GET `/api/worktree?projectID=P` содержит `{"directory":"SOURCE"}` и `{"directory":"OWNED","strategy":"git"}`, KEEP отсутствует. Порядок не фиксировать.

Выполнить DELETE `/api/worktree`.

```json
{"projectID":"P","directory":"OWNED","force":false}
```

Ожидать **204 и ровно ноль байт тела**. OWNED отсутствует на диске и в `git worktree list --porcelain`. Публичный список равен `[{"directory":"SOURCE"}]`. Git по-прежнему содержит SOURCE и KEEP.

**W03. Отказы до успешного DELETE.** Проверять HTTP 400 и точные JSON-объекты. Для SOURCE и незарегистрированного KEEP при корректном P и `force:false` подставить соответствующий канонический абсолютный путь в ответ. Ключ forceRequired обязательно присутствует со значением null. Отсутствие поля и false не соответствуют ожиданию.

```json
{"_tag":"WorktreeError","name":"WorktreeError","data":{"message":"Invalid worktree directory: ABS_PATH","forceRequired":null}}
```

Для OWNED при отсутствии ключа force ожидается ошибка разбора тела.

```json
{"_tag":"InvalidRequestError","message":"Missing key\n  at [\"force\"]","kind":"Payload"}
```

Сравнивать JSON без учёта порядка ключей, сохраняя точные строки и LF. После каждого отказа подтвердить прежние снимки, регистрации Git и inventory. OWNED остаётся доступен для последующего успешного DELETE.

**W04. Адресность.** До операций, после каждого отказа, после успеха и после остановки сравнивать действительные снимки SOURCE/KEEP. Проверять HEAD, refs, байты индекса, status, имена и хеши файлов. PARENT, контрольный файл и собственный процесс ожидания сохраняются. Не требовать неизменности удаляемой Git-регистрации OWNED внутри общего административного каталога.

**W05. Cleanup.** После удаления подтвердить живой сервис успешным GET. Выполнить штатный Native close по [W05 r01](rust-m5-worktree-tester-v1.1.md). В течение общего срока 10 с с отправки close получить ответ и exit 0. Фактически созданный обычный каталог `TMPDIR/opencode-rust-bridge-*`, зафиксированный до close, должен исчезнуть до уборки TMPDIR. Если профиль не создавался, не требовать его появления. Координатор отдельно проверяет отсутствие оставшихся процессов продукта. Преждевременный выход — провал. Только затем убрать свой процесс ожидания и весь собственный sandbox.

Команда из `rust/e2e`

```text
python3 -m unittest discover -s tests/worktree-cleanup -p 'test_*.py' -v
```

Не проверять callback, конфликты создания, принудительное удаление грязного дерева или автоматическое удаление worktrees при остановке сервера.
