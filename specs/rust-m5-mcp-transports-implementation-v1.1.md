# Исполнителю документации 6-016 v1.1

Менять только generate.py и manifest.json.gz в каталоге результата управляющего дерева. Сохранить изменения других участников. Не трогать тесты, эталон, приложение, настройки или задания. Один раз выполнить из корня `python3 specs/evidence/rust-m5/6-016/generate.py --output ABS_PATH` в целевой архив. При первом сбое остановиться. Сверку и тесты выполняет координатор.

Получить 14 файлов через git show по baseline и m3-profile из рабочего дерева, вычислить метаданные (splitlines) и сверить хеши всех входов. Текст файлов не публиковать. Original не запускать. Три набора source_refs по порядку операций T03 используют полные диапазоны файлов, кроме указанных строк.

- stdio. schema/client/stdio/connection и docs 80–89. client/registry. client/stdio/connection. Все test_refs — test-stdio и test-mcp.
- streamable-http. schema/client/connection, docs 137–144 и m3-profile 70–84. client/registry. client/connection. Все test_refs — test-mcp.
- client-websocket. protocol/handler/registry/socket/client. registry/client. registry/socket/handler. Везде test-attach и test-endpoint, для закрытия дополнительно test-socket.

Для stdio connect-list historical_refs на M0.06 /cases/1 и /cases/2. У HTTP connect-list n_refs на policy /original_reference/observed/allow/{catalog,mcp_methods}, M3 reference /connected, /direct_tool и /schema, M3 act /reference. У call на policy /original_reference/observed/allow/tool_result. У cancel-disconnect на cancel /original и /scope_boundaries, policy /original_reference/observed/allow/mcp_methods. Остальные n_refs и historical_refs пусты.

## Публичный контракт 6-016 / M5.15.r000 v1.1

Каталог результата `specs/evidence/rust-m5/6-016/`. Эталон reference.json SHA-256 `983b7ddc5ed30a76394b7486926279c8ef25038378865035732231eba918de86`. Проверяется документальный перечень manifest.json.gz. Исполнение девяти задач Rust проверяется отдельно.

**T01.** Верхний уровень содержит только schema_version (1), task (M5.15.r000), baseline, resolution, inputs, sources, transports, groups, gaps, counts. Baseline {version,revision} равен 2.3.2 на 0cb1d0f04eade50562487292f53f5146cb07734d. Resolution сохраняет declared_dependencies ["M0.31","M0.34"] и route "documented-mcp-fallback". Эти источники описывают провайдеров и медиа. Для MCP введены три каталожных ID по документации и закреплённому контракту.

**T02.** Восемь inputs {id,path,sha256}, id=path. Пятнадцать sources {id,revision,path,sha256,line_count}, revision=null только у m3-profile. SHA-256 целого файла, строки с 1. Ссылка {source_id,line_start,line_end} либо {input_id,pointer,sha256} для полной канонической записи JSON. Counts по размерам массивов. Проверить точные множества, схему, метаданные и хеши записей по reference, отсутствие дубликатов и оборванных ссылок.

**T03.** Transport {id,selector,direction,endpoint,source_refs,group_ids}. ID stdio и streamable-http соответствуют local и remote, direction host-to-server, endpoint null. Для client-websocket селектор совпадает с ID, direction client-hosted-server, endpoint /api/experimental/client-mcp. SSE внутри HTTP отдельного ID не получает. Source_refs транспорта равны объединению source_refs его групп.

Ровно девять групп {id,transport_id,operation,runtime_status,source_refs,test_refs,n_refs,historical_refs,gap_ids,deadline_ms}. ID равен M5.15.r.<transport_id>.<operation>. Каждый транспорт получает connect-list, call, cancel-disconnect.

**T04.** У HTTP первые две группы имеют scoped-observation, третья partial-observation. Остальные шесть source-only. Везде deadline_ms=null. Семь gaps {id,group_id,reason}, id=group_id+"#"+reason. Для HTTP cancel-disconnect причина missing-whole-operation-deadline, для шести остальных пробелов missing-current-runtime-witness. Сервер подтвердил отмену при сотрудничестве с клиентом. Общий срок закрытия этим не установлен. Прежние наблюдения stdio только у connect-list в historical_refs. В 4-013 наблюдали каталог HTTP. Наличие инструмента в запросе не доказывает его вызов. Вспомогательная утилита stdio и тексты тестов не подтверждают работу OpenCode через stdio в 2.3.2.

**T05.** Из каталога результата дважды вызвать `python3 generate.py --output ABS_PATH` с разными временными файлами. Выход 0, побайтовое совпадение обоих результатов с публикацией. JSON UTF-8 компактный, ключи отсортированы, без ASCII escaping и неконечных чисел. Один LF в конце документа, без LF при хешировании записей. Списки уникальны и отсортированы по ID, ссылки по (source_id,line_start,line_end) или (input_id,pointer). Gzip level 9, mtime 0, без filename.

### Уточнение T02 и T04 к v1.1

`n_refs` и `historical_refs` содержат ссылки JSON {input_id,pointer,sha256}. Первое поле хранит применимые текущие наблюдения, второе сохраняет исторические результаты их исходной версии. В `source_refs` и `test_refs` используются только диапазоны {source_id,line_start,line_end}. Тест в исходниках подтверждает наличие сценария.

У m3-profile значение revision равно null. Это сохранённый сценарий проверки профиля HTTP. Его диапазон входит в source_refs группы streamable-http connect-list и объединение ссылок её транспорта. Текущие наблюдения M3 находятся в n_refs этой группы. Результаты M0.06 остаются в historical_refs группы stdio connect-list.

На копиях проверить перенос historical ref в n_refs, пустой transports и удаление одного транспорта. Отклонить также согласованно сокращённую копию с удалёнными группами и обновлёнными counts. Обязательное множество содержит три транспорта. Хеши, статусы и область задания сохранены.
