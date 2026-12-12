# 5-018 / M4.08.r03 — реализация v1

**SYMLINK01.** Owned project содержит directory symlink `link` на sibling `external/`. Sentinel содержит `OUTSIDE_ORIGINAL\n`. Native запускается с `--filesystem-policy ABS_JSON`, `{"enabled":true}`, logical write, без formatter и permission config. `write({path:"link/sentinel.txt",content:"DENIED_REPLACEMENT\n"})` возвращает `{type:"error",code:"IO_ERROR",message:"Unable to write link/sentinel.txt"}` и isError true. Permission ask отсутствует. Тип и literal target ссылки, sentinel и оба дерева сохраняются.

**SYMLINK02.** Native и Original 2.3.2 передают exact model content `{"error":{"type":"tool.execution","message":"Unable to write link/sentinel.txt"},"content":[]}`. Сопоставить вызов, event, историю и provider. Два requests и `WRITE_DONE`; новый prompt в исходной Session и процессе даёт `NEXT_DONE`.

**SYMLINK03.** Независимо сравнить bytes, link type/target и оба дерева. Сохранить captures, teardown и первичную ошибку при сбое capture. Результат ограничен одной существующей directory symlink.

К-основание — существующий canonical workspace check и serializer явного файлового профиля. Н-основание M0.57.r02 подтверждает direct Sandbox service. Current Original probe `5b8862850630a8e828865298953458114d3592ba04c3024d936cdb6ec6dd0a13` подтвердил зарегистрированный write со включённым sandbox и разрешающими external_directory/edit rules. Product changes не нужны при подтверждённом Native результате. Публичный тест в `rust/e2e/tests/filesystem-policy/test_workspace_write.py` сохраняет прежние positive/traversal сценарии.
