# 4-066 / M3.20.r06 v1.0

RC-R01. Свести пять принятых границ: до/после admission (4-022), delivery (4-039), acquisition/release claim (4-061), повторный provider stream (4-062) и выполняемый безопасный echo/Job (4-057, с явно заимствованным Job proof из 4-048).
RC-R02. Десять разрешённых startup recovery в одном busy period; одиннадцатый завершается RECOVERY_EXHAUSTED до provider work. Новый root после завершения начинает с recovery ordinal1. Отличать startup ordinals, native physical attempts и логические шаги.
RC-R03. Проверять дубликаты по конкретному user/item, notice ID, callback/call ID, Job notification и provider request. Без общей гарантии exactly-once внешних эффектов. Транзакционное окно между execution.completed и release отдельно не наблюдалось.
RC-R04. К каждой строке прикрепить исходный акт и границы, указать что наблюдалось раньше и что проверено повторно на 97ed057d4c67ca83885681d13e3a69b9a6267590.

Reconciliation only: новых production/test изменений не требуется. В specs/evidence/rust-m3-crash-reconciliation/ добавить матрицу и акт со ссылками на checks. Перепроверить SHA в реестрах. Новый Original run не нужен.
