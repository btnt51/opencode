# 5-018 / M4.08.r03 — публичный контракт v1

Сначала отправить план. Меняется только тест в `rust/e2e/tests/filesystem-policy/test_workspace_write.py`. Переиспользовать публичный transport и lifecycle. Координатор предоставляет те же пять переменных `ROOT_FILESYSTEM_*` и owned sibling `external/`.

**SYMLINK01.** `project/link` — directory symlink на external, который содержит `sentinel.txt = "OUTSIDE_ORIGINAL\n"`. Native запускается с `--filesystem-policy ABS_JSON`, `{"enabled":true}`, logical write, без formatter и permission config. Provider вызывает `write({path:"link/sentinel.txt",content:"DENIED_REPLACEMENT\n"})`. Output — `{type:"error",code:"IO_ERROR",message:"Unable to write link/sentinel.txt"}` и isError true. Permission ask отсутствует. Link type/target, sentinel bytes и полные snapshots двух каталогов сохраняются.

**SYMLINK02.** Exact model content — `{"error":{"type":"tool.execution","message":"Unable to write link/sentinel.txt"},"content":[]}`. Completion/history/provider сохраняют error и call ID. Два requests и `WRITE_DONE`; свежий prompt в той же Session даёт `NEXT_DONE`.

**SYMLINK03.** Независимое чтение sentinel, `is_symlink`/literal `readlink` и снимки до/после. Capture сохраняется до assertions, первичная ошибка при сбоях не теряется. Public close/reap, exit0, закрытие owned pipes/readers/provider обязательны. Сохраняются предыдущие сценарии. Координатор исполняет runtime; tester выполняет AST/static checks.
