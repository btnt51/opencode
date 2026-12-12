# Публичная приёмка 5-001, версия 2

Тестовый профиль — Linux ARM64, `LANG=C.UTF-8`. Провайдер локальный. Координатор предоставляет абсолютные пути бинарника, Bun, host, временного проекта и отчётов. Для каждого случая использовать новую БД, собственные Session, inbox item и call ID. Управление — публичный JSONL агента с `--step-accounting logical --restart-recovery managed --tool-policy read --max-steps 4 --timeout-ms 5000`. Публичные документы — `rust-native-jsonl-test-operation.md`, `rust-m2a-public-contract.md`, `rust-m3c-public-contract.md` и `rust-native-read-public-corpus.md`.

- **DIR01A**. При `read({path:"cases/dir",offset:2,limit:2})` результат `type:"list-page"`, элементы `a.txt` и `b.txt` типа `file`, `truncated:true`, `next:4`. Точный текст `Read directory cases/dir, entries 2-3\na.txt\nb.txt\n[Output truncated. Continue reading with offset: 4]`.
- **DIR01B**. При `read({path:"cases/dir",offset:4,limit:2})` результат `type:"list-page"`, элемент `link` типа `symlink`, `truncated:false`, поле `next` отсутствует. Точный текст `Read directory cases/dir, entries 4-4\nlink`.
- **DIR04**. При `read({path:"cases/mixed"})` результат `type:"list-page"`, элементы `d/` (directory), `.hidden`, `a.txt`, `A.txt`, `ä.txt`, `z.txt` (file), `truncated:false`, поле `next` отсутствует. Точный текст `Read directory cases/mixed, entries 1-6\nd/\n.hidden\na.txt\nA.txt\nä.txt\nz.txt`.
- **DIR02**. Текст во всех случаях без завершающего LF. `tool.completed` несёт `output`, `content`, `callID`, имя `read` и `isError:false`. `session.history` и второй запрос провайдера содержат тот же текст и call ID. Всего два запроса, последнее сообщение `FILE_DONE`. Сравнить байты, типы и цели ссылок до и после.
- **DIR03**. Сохранить фактические результаты до assertions. Закрыть принадлежащую сессию публичным `close` и дождаться процесса за 10 секунд. Провайдер и каналы ввода-вывода завершены. Записать отдельный результат очистки.

Тесты хранятся в `rust/e2e/tests/epic5-directory/`. Перед изменениями сформулировать план. Статическая проверка Python через AST, публичные runtime-тесты запускает координатор. Тестовые ожидания закреплены результатами Original.
