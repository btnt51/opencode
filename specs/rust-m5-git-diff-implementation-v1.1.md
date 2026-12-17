# Реализация M5.18.r02 v1.1

**GD01. Основания.** Зависимость r01 принята. Н 2.3.2 — `specs/evidence/rust-m5/6-038/reference.json.gz`. 15 запросов, три режима, параметры, ошибки и сохранность repository. Нового Original не требуется. Публичный default context охватывает полный файл (2_147_483_647 строк). Источники и области наблюдения указаны в [описании](evidence/rust-m5/6-038/reference-scope.md). Публичные ответы в [эталоне](evidence/rust-m5/6-038/public.json).

**GD02. Публичная операция.** Реализовать GET `/api/vcs/diff` для исходного и созданного этим сервером выбранного worktree. Использовать настоящий Git и действующий VCS-путь. Готовность Git через GET `/api/vcs` для обеих Location обязательна по GD02. Working сравнивает HEAD с рабочей копией, branch — merge-base с рабочей копией, committed — merge-base с HEAD. Соблюдать base override, context, untracked files/folders, порядок записей и точные patch-строки эталона.

**GD03. Ошибки и выбор.** Все 15 status/body совпадают с безопасным эталоном. Отсутствующая base даёт подтверждённый ServiceUnavailableError. Неверные query дают точные 400. Не смешивать Session snapshot diff с VCS diff. Запрос к SOURCE не возвращает dirty-изменения SELECTED.

**GD04. Безопасность.** Production только `rust/cli/src/` продукта. Принимать Location в существующих границах SOURCE и зарегистрированного worktree, исключить произвольные каталоги. Запускать Git массивом аргументов, без shell и external diff. Сохранить M4 и supervision. Diff не изменяет HEAD, refs, index и файлы. Реализация общая, без cached fixture-ответов или специальных имён.

**GD05. Проверка и границы.** Тесты пишет отдельный тестировщик. Проверить 15 ответов и независимый изменённый случай. Повторить r01 и Session snapshot diff регрессии. Callback, конфликт занятой ветки, дополнительные провайдеры, большие/truncated и бинарные профили не квалифицируются. Сохранить обычный close/cleanup, не превращая его в приёмку r04.

### Уточнение GD04–GD05 от v1.1

Для независимого файла с точными байтами `++count\n+++ title\nbody\n` ожидаются три добавления и ноль удалений. Строки содержимого, похожие на заголовки diff, должны учитываться как добавления внутри hunk. Для используемого `git diff --no-index` код 1 означает найденные различия. Реальные ошибки Git нельзя превращать в успешный пустой diff или добавленный файл. Границы M4 и публичная поверхность сохраняются. После каждого намеренного изменения сравнить оба снимка до и после чтения. Успех требует живого сервиса до штатного close.

## Публичный контракт M5.18.r02 v1.1

**GD01. Входы и запуск.** Новые файлы только `rust/e2e/tests/git-diff/`. Координатор предоставляет прежние абсолютные runtime-пути и `OPENCODE_TEST_GIT_DIFF_CASES` с SHA-256 `b6781d02d9babf55036b543ec913c5b07eb63411f6339da79736eaa553b3f5e9`.

Файл содержит 15 объектов `{case,location,query,http,body}`. Разрешено копировать безопасный файл с проверкой SHA. Использовать публичный serve/auth-профиль W01–W05 r01 из [публичного задания 6-018](rust-m5-worktree-tester-v1.1.md). Допустим неизменённый публичный worktree-драйвер. Сервер запущен с `--directory SOURCE`, `--port 0`, `--tui-compat on`, tool-policy none. Модель не вызывается.

Все пути внутри собственного временного sandbox. Чистые HOME/XDG, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, без remotes/hooks/drivers. Собственная Git identity Fixture / fixture@example.invalid. Обычные файлы mode 0644, UTF-8/LF.

**GD02. Точный fixture.** Создать SOURCE, `git init -b main`. В коммите A два файла.

- story.txt содержит строки `line-00\n` … `line-19\n`.
- obsolete.txt содержит `remove one\nremove two\n`.

Создать ветку baseline-a на A. На main добавить main-only.txt с `only on main\n`, коммит C.

На **том же сервере** Basic GET `/api/location?location[directory]=SOURCE` возвращает project.id=P. Выполнить Basic POST `/api/worktree`.

```json
{"projectID":"P","from":"ABS_SOURCE","directory":"ABS_PARENT","name":"selected-a","branch":"baseline-a"}
```

PARENT предварительно отсутствует. Ожидается 200 и `{"directory":"ABS_PARENT/selected-a"}`. Это SELECTED. Его HEAD отсоединён на A. В SELECTED заменить строку line-10 на `feature commit`, сохранив LF. Сделать коммит B. Проверить merge-base main/HEAD=A.

Дождаться через GET `/api/vcs` с Location query для SOURCE и SELECTED публичного `data.provider:"git"`. Первым выполнить эталонный `clean` для working SELECTED.

Затем в SELECTED выполнить изменения.

- staged file.txt содержит `line in index\n`, добавить в index.
- story.txt содержит исходные 20 строк, но line-10 заменена на `dirty строка`.
- Удалить obsolete.txt.
- untracked.txt содержит `untracked content\n`.
- new/alpha.txt содержит `alpha\n`.
- new/beta.txt содержит `beta\nsecond\n`.

**GD03. Пятнадцать сравнений.** Для каждой записи эталона выполнить GET `/api/vcs/diff` на том же сервере, добавив URL-encoded `location[directory]` согласно `location` и ровно `query` записи.

Сравнить status и полное body. Заменять только `body.location.directory` со значений `$SOURCE`/`$SELECTED` на реальные пути. Порядок массивов, JSON-типы, отсутствие/наличие полей, patch-пробелы, табуляция и конечные LF существенны. Порядок ключей объектов несущественен.

Набор включает working, context 0, context 3/folders, branch/committed с base и без, base HEAD, отсутствующую base, четыре неправильных query и чистый SOURCE. Default context сохраняет все строки 00–19.

**GD04. Независимый контроль.** После 15 сравнений добавить в SELECTED новый файл с уникальным собственным именем и LF-содержимым. Повторить working с `context=0,untracked=files`. Прежние записи неизменны, новая added-запись появляется в правильном порядке. Её patch сверить независимой read-only Git-командой `git diff --no-index --patch --no-ext-diff --no-renames --unified=0 -- /dev/null RELATIVE_NAME`, запущенной из SELECTED. Exit 1 для различий ожидаем. Удалить этот собственный untracked-файл и подтвердить возвращение прежнего ответа compact.

**GD05. Сохранность и завершение.** До и после чистого запроса и серии чтений сравнить в обоих деревьях HEAD, refs, байты index, status и файлы. Для дополнительного случая снимать новый baseline после намеренного изменения. Diff ничего не меняет.

Штатный Native close, успех, exit 0 и cleanup ≤10 с до собственной уборки. В конце удалить только свои worktrees/sandbox. Из продуктового `rust/e2e`

```text
python3 -m unittest discover -s tests/git-diff -p 'test_*.py' -v
```

Не обращаться к другим каталогам, Session diff или сторонним VCS-провайдерам.

### Уточнение GD04–GD05 от v1.1

**GD04.** Создать внутри SELECTED собственный файл с безопасным относительным именем, отличным от имён эталонной фикстуры, и точными байтами `++count\n+++ title\nbody\n`. Выполнить прежний compact-запрос с `mode=working&context=0&untracked=files`. Новая запись должна иметь `status:"added"`, `additions:3`, `deletions:0`. Патч сравнить с независимым Git-результатом. Для `git diff --no-index` код 1 ожидается при обнаружении различий. Ошибка выполнения недопустима. Все прежние записи должны сохраниться. Удалить только созданный файл и повторить запрос. Требуется точное возвращение к исходному compact-ответу.

**GD05.** После намеренного создания и после намеренного удаления файла отдельно снять действительное предшествующее состояние обоих репозиториев SOURCE и SELECTED. Каждое последующее чтение должно сохранить этот снимок, включая последнее чтение compact. Проверять сохранность HEAD, refs, индекса и файлов прежним способом. Сервис должен оставаться живым до штатного close. Преждевременное завершение отклоняется. Все действия выполняются только в собственном одноразовом SOURCE и созданном через публичный API SELECTED. Все 15 эталонных сравнений и остальные условия v1.0 неизменны.
