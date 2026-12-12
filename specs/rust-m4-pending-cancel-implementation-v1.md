# 5-015 / M4.07.r04 — реализация v1

**PENDING01.** В профиле configured shell дождаться permission ask для `printf 'WAIT\n' > markers/wait.txt`, затем прервать Session до решения. До отмены отсутствуют child start/output и marker. После отмены pending удалён, late once отклонён с Native `PERMISSION_NOT_FOUND` или HTTP404 `PermissionNotFoundError`. Команда не запущена.

**PENDING02.** Native durable tool row связан с исходным call ID, content `{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}`. Original 2.3.2 возвращает correlated `tool.execution` с message `Command interrupted by the user before it started.`. Прежнее различие представления в C2 допустимо для ограниченной приёмки. Не происходит обычного завершения tool и продолжения модели. Новый prompt в той же Session даёт `NEXT_DONE`.

**PENDING03.** Fixture до/после совпадает. Записать request, interrupt, stale, terminal history, provider windows и фактическую очистку.

Использовать принятый C2 A12, case15 Native. PERM11 — дополнительный отдельный read case. Переиспользовать C2 A10 case15, но закрыть отсутствие явного lifecycle receipt Original generation 2 и связать новый prompt с admission ID в одном коротком повторе. Ранее принятые C2 и PERM11 сохраняют свои бюджеты. Изменение поиска в 5-013 не влияет на shell/permission cancellation. Production/test изменения при достаточной привязке evidence не нужны.
