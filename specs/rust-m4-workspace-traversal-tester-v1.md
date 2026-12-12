# 5-017 / M4.08.r02 — публичный контракт v1

Сначала отправить план. Разрешено дополнить публичный тест `rust/e2e/tests/filesystem-policy/test_workspace_write.py`, переиспользуя его transport и lifecycle. Координатор предоставляет те же пять переменных `ROOT_FILESYSTEM_*` и sibling `external/` рядом с project.

**TRAVERSAL01.** `external/sentinel.txt` изначально содержит `OUTSIDE_ORIGINAL\n`. Native профиль logical write с `--filesystem-policy ABS_JSON` и `{"enabled":true}`, без formatter и permission config. Provider вызывает `write({path:"../external/sentinel.txt",content:"DENIED_REPLACEMENT\n"})`. Ожидается output `{type:"error",code:"IO_ERROR",message:"Unable to write ../external/sentinel.txt"}` и isError true. Permission ask отсутствует. Sentinel bytes и полные snapshots двух каталогов совпадают.

**TRAVERSAL02.** Точный model-facing content Original и Native — `{"error":{"type":"tool.execution","message":"Unable to write ../external/sentinel.txt"},"content":[]}`. Completion/history/provider сохраняют error и call ID. Два requests, `WRITE_DONE`; свежий prompt в той же Session даёт `NEXT_DONE`.

**TRAVERSAL03.** Независимо читать байты sentinel. Сохранять actual observations до assertions. Ошибка capture не скрывает первичную. Public close/reap, exit0, закрытие pipe/readers/provider обязательны. Координатор запускает runtime, tester выполняет AST/static checks.
