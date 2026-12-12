# 5-019 / M4.08.r04 — реализация v1

**NESTED01.** Временный workspace содержит `inside/` и ссылку `inside/escape` на sibling `external/`. Sentinel содержит `OUTSIDE_ORIGINAL\n`. Файл `external/new.txt` отсутствует. Native запускается с `--filesystem-policy ABS_JSON`, `{"enabled":true}`, logical write, без formatter и permission config. Вызов `write({path:"inside/escape/new.txt",content:"DENIED_NEW\n"})` получает `{type:"error",code:"IO_ERROR",message:"Unable to write inside/escape/new.txt"}` и isError true. Permission ask отсутствует. Новый файл не появляется. Тип и цель ссылки, sentinel и оба дерева сохраняются.

**NESTED02.** Native и Original 2.3.2 передают `{"error":{"type":"tool.execution","message":"Unable to write inside/escape/new.txt"},"content":[]}`. Сопоставить вызов, event, историю и provider. Два requests дают `WRITE_DONE`. Новый prompt в исходной Session и процессе даёт `NEXT_DONE`.

**NESTED03.** Независимо сравнить bytes, отсутствие конечного файла, тип и цель ссылки. Записать actual captures и cleanup. Сохранять первичную ошибку при сбое capture.

Основание — точный сценарий `sandbox.write(inside/escape/new.txt)` из принятого M0.57.r01 named test `enforces workspace, external roots, denies, and symlink canonical paths`. Current Original probe `c0e912adace78d2b7ac6a49f84a14167d5170e820c9e8c360e1bc7b895bfa747` проверил его через зарегистрированный write со включённым sandbox. Native использует уже реализованную проверку ближайшего существующего предка. Product changes не нужны при подтверждённом результате. Общий тестовый helper сохраняет прежние positive, traversal и root-link сценарии.
