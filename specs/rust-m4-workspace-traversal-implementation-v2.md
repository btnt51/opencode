# 5-017 / M4.08.r02 — реализация v2

Заменяет v1. IDs **TRAVERSAL01–03** сохранены. Попытка 3.

**TRAVERSAL01.** Включённый `--filesystem-policy` без permission config отклоняет `write({path:"../external/sentinel.txt",content:"DENIED_REPLACEMENT\n"})`. Native output остаётся `{type:"error",code:"IO_ERROR",message:"Unable to write ../external/sentinel.txt"}` и isError true. Exact model content Original — `{"error":{"type":"tool.execution","message":"Unable to write ../external/sentinel.txt"},"content":[]}`. Sentinel `OUTSIDE_ORIGINAL\n`, оба дерева и отсутствие permission ask подтверждены в A2 и сохраняются.

**TRAVERSAL02.** Canonical error content сохраняется в completion/history/provider с тем же call ID. Два requests и `WRITE_DONE`; новый prompt той же Session и процесса даёт `NEXT_DONE`.

**TRAVERSAL03.** Independent byte/snapshot checks, actual captures и cleanup обязательны. Сохранить первичную ошибку при capture failure.

Причина A2 — `logical.rs::model_error` возвращает plain message при отсутствии permission profile с tool policy write. Включённый filesystem profile является явным configured режимом. Учитывать его в существующем выборе canonical envelope. Разрешённый production путь — `rust/cli/src/agent/logical.rs`. Gate, structured IO_ERROR и успешный output сохраняются. Trusted без filesystem flag сохраняет прежний plain error.

Новый Original запуск не нужен: точный outcome и cleanup уже установлены A1. Повторить traversal, filesystem-policy positive/validation, trusted-write и полные Rust fmt/build/test/clippy, canonical check, независимое ревью. A1/A2 остаются в истории.
