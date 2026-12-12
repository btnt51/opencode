# 5-019 / M4.08.r04 — публичный контракт v1

Сначала отправить план. Меняется только тест в `rust/e2e/tests/filesystem-policy/test_workspace_write.py`. Переиспользовать публичный transport и lifecycle. Координатор предоставляет те же пять переменных `ROOT_FILESYSTEM_*` и owned sibling `external/`.

**NESTED01.** `project/inside/escape` указывает на external. Sentinel содержит `OUTSIDE_ORIGINAL\n`, а `external/new.txt` отсутствует. Native запускается с `--filesystem-policy ABS_JSON`, `{"enabled":true}`, logical write, без formatter и permission config. Provider вызывает `write({path:"inside/escape/new.txt",content:"DENIED_NEW\n"})`. Output — `{type:"error",code:"IO_ERROR",message:"Unable to write inside/escape/new.txt"}` и isError true. Permission ask отсутствует. Новый файл не появляется, link type/target, sentinel bytes и оба дерева сохраняются.

**NESTED02.** Exact model content — `{"error":{"type":"tool.execution","message":"Unable to write inside/escape/new.txt"},"content":[]}`. Completion/history/provider сохраняют error и call ID. Два requests и `WRITE_DONE`. Свежий prompt в той же Session даёт `NEXT_DONE`.

**NESTED03.** Независимое чтение sentinel, проверка отсутствия нового файла и literal `readlink` до и после. Capture сохраняется до assertions и не скрывает первичную ошибку. Public close/reap, exit0, закрытие owned pipes/readers/provider обязательны. Сохраняются предыдущие сценарии. Координатор исполняет runtime. Tester выполняет AST/static checks.
