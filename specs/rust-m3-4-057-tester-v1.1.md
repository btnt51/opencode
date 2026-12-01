# 4-057 v1.1 — публичные наблюдения CW-R01/R03

Один контролируемый исходный User и один запрос echo. В SDK Promise async execute(input, context) возвращает объект {content: input.text}; при blocked нет возврата.

- CW-R01. После двух heartbeat внутри callback прочитать native session.history. Один исходный User, Assistant с настоящим call ID и исходными аргументами, без успешного результата. Native role/tool_calls/tool_call_id достаточно. Сопоставлять identity только внутри запуска.
- CW-R03a/b. Открыть тот же профиль новым managed owner. Старому вызову соответствует aborted error. В первом primary после начальных system instructions идут исходный User, Assistant с content null и прежним call ID/args, Tool с тем же tool_call_id, User с текстом «The server restarted while you were working. Continue from where you left off without repeating completed work.» Tool content при декодировании JSON равен {"error":{"type":"aborted","message":"Tool execution interrupted: echo"},"content":[]}. JSON key order несущественен.
- CW-R03c. Provider отвечает финальным текстом, не запрашивая новый echo. Дождаться idle, проверить User, invocation и результат по одному, callback entry count=1. При последующем terminal reopen новых вызовов нет. Сохранить отдельный ранее принятый сценарий со сбоем уже после committed pair.

CW-R02/R04/R05 по v1. Требуются реальная смерть owner/bridge, профиль с управляемым фиксированным echo и наблюдение Job с тем же cut. Эталон 2.3.2 — specs/evidence/rust-m3-crash-owned-work/original.json и first-recovery-primary.json.gz.
