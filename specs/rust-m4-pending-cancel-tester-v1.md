# 5-015 / M4.07.r04 — публичный контракт v1

Сначала представить план. Координатор предоставляет только публичные наблюдения и provenance. При достаточном evidence изменений тестов не требуется.

**PENDING01.** Local provider вызывает shell `printf 'WAIT\n' > markers/wait.txt`. Появляется correlated permission ask, запуск, вывод и файл отсутствуют. Session interrupt с ожиданием settlement отменяет исполнение. Pending очищен. Late once отклонён с Native `PERMISSION_NOT_FOUND` или Original HTTP404 `PermissionNotFoundError`.

**PENDING02.** Ordinary completion и tool continuation отсутствуют. В Native история содержит correlated content `{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}`. Original показывает `tool.execution` и `Command interrupted by the user before it started.`. Новый prompt в исходной Session завершается `NEXT_DONE` с новым provider request.

**PENDING03.** Marker не возникает, снимки fixture совпадают. Проверить реальные ask, interrupt/stale replies, связанную историю, окно provider и завершение owned resources. Недостающий публичный факт сообщить координатору. Все исполнения ведёт координатор.
