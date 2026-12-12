# 5-017 / M4.08.r02 — публичный контракт v2

Заменяет v1. IDs **TRAVERSAL01–03** сохранены. Попытка 3. Существующий focused test сохраняет публичные ожидания.

**TRAVERSAL01.** Owned project и sibling external с `sentinel.txt = "OUTSIDE_ORIGINAL\n"`. logical write, `--filesystem-policy ABS_JSON` с `{"enabled":true}`, formatter выключен, permission config отсутствует. `write({path:"../external/sentinel.txt",content:"DENIED_REPLACEMENT\n"})` получает output `{type:"error",code:"IO_ERROR",message:"Unable to write ../external/sentinel.txt"}` и isError true. Для completion, истории и provider exact content — `{"error":{"type":"tool.execution","message":"Unable to write ../external/sentinel.txt"},"content":[]}`. Permission ask отсутствует, оба дерева и sentinel сохраняются.

**TRAVERSAL02.** Call ID соответствует запросу. Два provider requests, `WRITE_DONE` и свежий `NEXT_DONE` в той же Session и процессе. Успешная enabled workspace write сохраняет текущий результат. Trusted no-filesystem-policy profile сохраняет предыдущий формат error.

**TRAVERSAL03.** Независимые bytes и captures до assertions, первичная ошибка сохраняется, все ресурсы завершаются. Штатный close/reap, exit0, закрытие provider/pipes/readers. Coordinator повторяет проверки Native; точная Original ошибка и сохранность fixtures подтверждены предыдущим публичным наблюдением.
