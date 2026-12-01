# 4-057 v1.1 — уточнение CW-R01/R03

Эталон — managed Original 2.3.2, specs/evidence/rust-m3-crash-owned-work/original.json и first-recovery-primary.json.gz.

- CW-R01. До SIGKILL доступная через native session.history identity включает Assistant и действительный echo call ID/исходные arguments. Running подтверждается в самом callback. В этот момент успешный результат отсутствует.
- CW-R03a. После смерти owner тот же вызов получает aborted result с type aborted и message «Tool execution interrupted: echo». Исходный User один.
- CW-R03b. Первый recovery primary с учётом обычных начальных инструкций затем содержит исходного User, Assistant с content null и прежним echo call ID/arguments, Tool с тем же tool_call_id и JSON content {"error":{"type":"aborted","message":"Tool execution interrupted: echo"},"content":[]}, User со стандартным restart notice из receipt.
- CW-R03c. Controlled recovery response завершает Session финальным текстом. Старый callback не повторяется в этом сценарии. Общей гарантии exactly-once для побочных эффектов нет.

Нужен узкий durable pending-invocation checkpoint до запуска callback. Public history показывает pending invocation. Нормальное завершение атомарно заменяет её одной committed pair. При восстановлении ошибка фиксируется до уведомления и сборки первого primary. Сохранить уже завершённую пару при повторном открытии и прежние профили. Область изменений — владеющие этой записью, публикацией, выполнением echo и восстановлением части rust/cli/src/agent.rs и agent/*.rs. Остальные требования v1 действуют.
