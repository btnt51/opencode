# 4-057 / M3.20.r05 — сбой внутри выполняемой работы, v1.0

После приёмки M3.18. Исторический M3A SIGKILL произошёл уже после committed tool во время provider continuation. Этот case проверяет другую точку.

- CW-R01. Реальный model tool call запускает существующий безопасный echo через публичный SDK. Тестовый plugin заменяет execute обработчиком, использующим только фиксированный token и заранее заданные файлы в собственном временном каталоге. Внутри execute фиксируются entry и актуальный blocked witness до bounded release. Новый production tool не нужен.
- CW-R02. SIGKILL после подтверждённого blocked, до return и сохранённого результата. Отдельно установить смерть Rust owner и принадлежавшего ему bridge/plugin процесса.
- CW-R03. Новый штатный owner открывает профиль при совместимой recovery policy. Один исходный input и сохранённая committed history; нельзя синтезировать successful tool result. Повтор незавершённой работы допустим. Управляемый повтор завершается с новым invocation witness. Форму незавершённого вызова и первого recovery primary сопоставить с отдельным Original SDK-tool-held evidence.
- CW-R04. Переиспользовать 4-048 для Job только при совпадающем SIGKILL внутри активного callback, durable marker, доказанной смерти owner и Session notification. Незавершённая future не возобновляется.
- CW-R05. Ограничены echo/чтением фиксированного owned input, локальным управляемым provider и наблюдениями. Production изменения только при реальном дефекте в owning recovery/bridge/commit paths. Не требуются shell, model-selected paths/commands, CodeMode, внешняя сеть или exactly-once для незакоммиченных эффектов.

При отсутствии совпадающего Original witness нужен один targeted run: state/history и первый recovery request посреди safe tool. Профиль, process tree и release gate документирует координатор. Проверить retained recovery/tool cases и review.
