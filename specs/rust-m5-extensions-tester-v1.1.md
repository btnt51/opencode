# Тестирование 6-022 v1.1

Сначала отправить план. Менять только tests/ в каталоге результата управляющего дерева. Открывать только этот бриф, публичные reference.json, manifest.json.gz и свои тесты. CLI генератора разрешено вызывать из теста, не читать его, исходники, технические приложения или материалы по ссылкам. Не вызывать приложение. Сверять подтверждения с безопасной проекцией reference, изменения проверять на копиях. Проверка из каталога результата `python3 -m unittest discover -s tests -p 'test_*.py' -v`. Запускает координатор.

## Публичный контракт 6-022 / M5.20.r000 v1.1

Каталог результата `specs/evidence/rust-m5/6-022/`. Эталон reference.json SHA-256 `d5d45641c34a8fcff428c71b162385749fde88d0e316e893455f6027fa8f88d3`. Публикация документальная. Исполнение операций не засчитывается.

**G01.** В manifest.json.gz ровно поля schema_version=1, task=M5.20.r000, baseline, inputs, sources, operations, bindings, cases, groups, gaps, exclusions, counts. Baseline {version,revision} равен 2.3.2 на 0cb1d0f04eade50562487292f53f5146cb07734d. Эталон фиксирует 24 входа, 59 исходных файлов, 23 операции, 37 привязок, 316 случаев, 46 задач, 208 пробелов и два исключения.

- operations {id,surface,binding_ids,case_ids}. По 7 plugin и editor с парой Promise и Effect каждый, 3 http, model.websearch, codemode.execute, codemode.search, codemode.tools-call, codemode.fetch, codemode.path. Различать plugin.reference.list, editor.reference.list, http.reference.list.
- bindings {id,operation_id,mode,refs}, режим promise, effect, http, model или codemode. Для HTTP также identifier без префикса http., method и path. GET /api/websearch/provider, POST /api/websearch, GET /api/reference.

**G02.** groups {id,operation_id,kind,case_ids,gap_ids}. По две задачи M5.20.r.<operation-id>.<kind> для каждой операции, kind равен success или failure-policy. В cases {id,operation_ids,group_kinds,kind,variant,refs,source_refs,test_refs,n_refs,historical_refs} различать normal, error, policy, registration, instructions, event, scope и declaration. Variant — параметр или null. Обязательны оба callback, пять встроенных провайдеров, обновления, инструкции, path под флагом и фоновое задание. 11 diagnostic.* — декларации. Исключения {id,reason,refs,source_refs} для codemode-library-api и core-check.

**G03.** inputs {id,path,sha256,revision}, id=path. sources {id,revision,path,sha256,line_count}. Диапазоны source_refs/test_refs {source_id,line_start,line_end} с единицы включительно. Остальные ссылки {input_id,pointer,sha256} используют RFC6901 и хеш полной записи. refs связывают основания, n_refs — наблюдения в их исходном объёме, historical_refs — предыдущую версию. У редактора собственная ошибка вызова не предполагается. gaps {id,case_id,reason}, id=case_id+"#"+reason. Здесь 190 missing-current-runtime и 18 scope-incompatible.

**G04.** Канонический JSON UTF-8, ensure_ascii=False, sort_keys=True, separators=(",",":"), allow_nan=False. Один LF в конце документа, без LF при хешировании записей. Gzip level 9, mtime 0, без filename. Списки уникальны и отсортированы по id, множества ID лексикографически, ссылки по полям адреса. Два запуска `python3 generate.py --output ABS_PATH` на разных путях должны дать побайтно одинаковую публикацию.

**G05.** Сверить точные множества, все связи и хеши с expected_counts, operation_bindings, case_links, record_hashes и field_hashes эталона. Отвергнуть удаление и добавление операции, привязки, случая, задачи, согласованно сокращённую копию, неверную связь, хеш, версию, категорию доказательства и потерю пробела.


### Уточнение G03 к v1.1

Обновлён только хеш входа 6-012. Все хеши записей и правила G01–G05 сохраняются. Поле task результата должно буквально равняться M5.20.r000 независимо от сравнения с эталоном.


### Представление данных G02, G03 и G05

В variant разрешено значение JSON, включая null, строку, массив и объект. Например, у тестового варианта есть title и parameter, у ответа HTTP — метаданные ошибки. Тип, содержимое и порядок в массиве проверяются по хешу полной записи. Все 46 задач представлены коллекцией groups. Отдельного массива tasks нет.

В pointer используется строка RFC6901 без решётки, пустая для корня либо начиная с /. Экранирование ~0 и ~1. Ключ field_hashes образуется как input_id + "#" + pointer. Например, /rows/0 у INPUT соответствует ключу INPUT#/rows/0, пустая строка соответствует INPUT#.

При проверке согласованно сокращённой копии удалить запись, убрать все её зависимости и ссылки на неё и пересчитать соответствующие counts. Множества и связи по исходному reference остаются обязательными. Эталон при этой проверке не изменять.
