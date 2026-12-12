# Публичная приёмка REF-JOURNAL-BATCH-SEARCH v1

Рабочее дерево `rust/target/seq-refactor-worktree`. Сначала план и перечень пробелов. Использовать публичные интерфейсы CLI и HTTP, существующие сценарии и их фикстуры. Регрессии добавлять только при конкретном пробеле.

- **RFS-1** Конечный журнал, follow, фрагменты, повторное открытие, пустая Session, две независимые Session, большой журнал, видимость usage, валидные и невалидные курсоры. Использовать `rust/e2e/tests/m3-session-log`.
- **RFS-2** Допустимый batch сохраняет порядок. Превышение лимита возвращает `LIMIT_EXCEEDED`, сохраняет pending items и историю без частичной доставки. Проверить Unicode, кавычки и обратные слеши. Использовать `m3-batch-allowance` и сценарии `test_idle_resume_history_capacity_preflight` и `test_whole_initial_steer_batches_preflight_without_partial_changes`.
- **RFS-3** Сохранить вывод grep/glob, metadata, truncation, ошибки и отмену. Проверить частично полученную длинную строку, EOF без LF, CRLF, пустые строки, lossy Unicode, малформатный вывод и большой поток строк. Использовать `native-search` и `native-search-permission`.

Команды запускают `python3 -m unittest` из `rust/` с `PYTHONPATH=e2e` и `PYTHONDONTWRITEBYTECODE=1`. Координатор предоставляет release-бинарник и фиксированные Bun, хост и ripgrep. В отчёте указать реальные результаты и наблюдаемые ошибки.
