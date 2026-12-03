# M3.11.location-host v1.1 — уточнения к v1.0

LH-R01. Bearer token 32–128 допустимых ASCII-символов, например location_test_ плюс UUID hex. Проверить неизвестное поле и сочетание с --tui-compat on. Ожидается INVALID_ARGUMENTS без вызова провайдера.

LH-R02. Последовательно prompt, awaitIdle и history по A/read, B/question, A/read. Провайдер отвечает обычным текстом. Проверить точные model и каталоги, request IDs, идентичность созданной Session и принятого ввода по публичным ответам. Повторный create B с другой разрешённой A и reopen той же БД сохраняют B.

LH-R03. Обе Location явно используют read. Вызов read({"path":"marker.txt"}); собственный уникальный call ID на каждую операцию. Отказ A проверяется по соответствующему tool result в истории (tool_call_id, name read, isError true, output.type error и output.code PERMISSION_DENIED). B получает ONLY_B в результате и запросе продолжения. Два отказа проверяются по отдельности. Файлы после проверок совпадают с исходными.

LH-R04. Два параллельных HTTP session.resume на удержанном запросе A. Сначала подтвердить присоединение и один provider request, отпустить gate, затем дождаться обоих ok:true,result:null с исходными request IDs и завершения общего period. Для проверки совместимости использовать OPENCODE_LOCATION_OLD_BIN: создать базу с временным lexical symlink в --directory, закрыть старый сервер, открыть candidate c тем же путём и базой без manifest. Пустой sessionID для session.wake даёт HTTP 400 INVALID_REQUEST, история отсутствующей Session — 404 NOT_FOUND.

Применяются команды, каталог и права записи v1.0.
