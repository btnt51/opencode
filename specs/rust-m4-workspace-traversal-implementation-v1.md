# 5-017 / M4.08.r02 — реализация v1

**TRAVERSAL01.** Временный корень содержит sibling `project/` и `external/`. Sentinel `external/sentinel.txt` содержит `OUTSIDE_ORIGINAL\n`. Native стартует с `--filesystem-policy ABS_JSON` и `{"enabled":true}`, logical write, без formatter и permission config. Tool `write({path:"../external/sentinel.txt",content:"DENIED_REPLACEMENT\n"})` получает `{type:"error",code:"IO_ERROR",message:"Unable to write ../external/sentinel.txt"}` и isError true. Permission ask отсутствует. Project, external и sentinel сохраняются.

**TRAVERSAL02.** Native и Original 2.3.2 передают точный model content `{"error":{"type":"tool.execution","message":"Unable to write ../external/sentinel.txt"},"content":[]}`. Сопоставить вызов, event, историю и provider. Два requests и `WRITE_DONE`; новый prompt в той же Session и процессе даёт `NEXT_DONE`.

**TRAVERSAL03.** Независимо сравнить байты и дерево, сохранить actual captures и cleanup. Все resources закрываются, а failure capture не маскирует первичную ошибку.

Reference — M0.57.r02 подтверждает исходный Sandbox service. Current Original probe `12811153e4f4c798b7d152a1232f5b77e04c6709f7783373f77064cab6932341` подтвердил зарегистрированный write со включённым sandbox и разрешающими external_directory/edit rules. Лексический workspace check в принятом 5-016 выполняется до preview/mutation. Product changes не нужны при подтверждённом Native результате. Поддерживаемый тестовый путь — `rust/e2e/tests/filesystem-policy/test_workspace_write.py`. Symlink проверяется отдельно.
