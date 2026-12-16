# Исполнителю документации 6-011 v1.1

Сейчас создать только generate.py и manifest.json.gz в каталоге результата управляющего дерева rust-foundation. Другие изменения сохранять. Тесты, входы, reference, приложение и задания не менять. Из корня один раз выполнить `python3 specs/evidence/rust-m5/6-011/generate.py --output ABS_PATH`. При первой ошибке остановиться. Сверку и тесты выполняет координатор.

Сверить 13 входов и хеши. Данные и адреса получать из первичных актов независимо от проверочных хешей. В inventory.contexts, success.rows и editors.rows выбрать promise.*. В effects.rows использовать rowKey, в errors.rows для редактора префикс editor.promise. В refs включить эти исходные записи (inventory только для context) и reconciliation /facets/N с тем же key, сверить привязки. Статусы из errors orderingStatus и rejectionStatus. В normal все элементы success или editors witnesses, stockPositiveWitnesses и errors normalOutcomeWitnesses. В effect все effects witnesses и additionalEffectObservations. Для общих случаев использовать errors /mechanisms/KEY для пяти применимых ключей, /returnedControls/0,4,5 и /scenarios/2. Всем применимым методам ссылка на целую запись, каждому вложенному элементу evidence и cases отдельный case.

Helper — exports /rows/10,462,494 с суффиксом /methods/0, effects /rows/914 и core /testResults/491. Новый Original не нужен. Не переносить исторические результаты на новую версию.

## Публичный контракт 6-011 / M5.09.r000 v1.1

Каталог — `specs/evidence/rust-m5/6-011/`. Вход reference.json, SHA-256 `8ffadaefcca1fc5818d1a1242ef3c768d00778a462ad2d9200e1cd81f88f6c79`. Выход manifest.json.gz. Точные верхние ключи

```text
schema_version task baseline historical inputs callables helpers mechanisms controls scenarios tasks counts
```

Первые пять значений соответствуют reference, counts равны expected_counts. В inputs записи {id,path,sha256}. Текущая 2.3.2 и историческая 2.0.16 разделены.

**P01.** В callables 104 записи context:promise.PATH и 60 callback-editor:promise.PATH. Одинаковые PATH не объединяются. Запись {id,domain,method,refs,applicability,ordering_status,error_status,cases}. Domain равен первому сегменту PATH с префиксом editor. для редакторов. Method — оставшийся суффикс, для context:promise.rpc адресная метка $call.

**P02.** Ровно 328 уникальных tasks {id,callable_id}. Для каждого метода создать M5.09.r.DOMAIN.METHOD.transform-order и M5.09.r.DOMAIN.METHOD.error. Отдельный helper не получает задач.

**P03.** Ref {input_id,pointer,sha256}, адрес RFC6901. SHA-256 полной записи по этому адресу. Case {id,kind,ref}, id=input_id+"#"+pointer. Разные адреса не схлопывать. Для каждого метода сохранить все normal и effect, статусы и связи. Для каждой applicability добавить case mechanism на запись соответствующего механизма. Добавить case control для всех редакторов и методов с последним сегментом transform, reload, hook (контроль 0), для rpc и rpc.register (4), для event.subscribe (5). Пять context hook связать со сценарием HE-HOOK-ORDER-01 через case scenario. Всего 886 привязок, распределение в callable_case_counts.

Mechanisms, controls и scenarios представлены массивами {id,ref,cases}. ID механизма — ключ, контроля — исходное поле family, сценария — его id. У всех 36 вложенных случаев kind соответствует виду владельца в единственном числе. Одна запись helpers {id,alias_refs,effects_ref,normal_ref}, id=@opencode/plugin:Plugin.define. Три ссылки на экспорты, запись эффектов и отдельное положительное наблюдение. Контекстные ограничения, отсутствие отдельного канала ошибок и общий механизм не доказывают запуск для каждого метода.

**P04.** Все коллекции и cases сортируются лексикографически по id, refs и alias_refs по (input_id,pointer), applicability по значению. Внутренний порядок исходных записей при хешировании не менять. Канонический JSON UTF-8 по json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False). Хеши без LF. Файл содержит JSON с одним LF в конце, gzip level 9, mtime 0, пустое имя.

**P05.** Точные множества и SHA-256 записей заданы reference.record_hashes[collection][id]. Все ссылки сверяются с reference.field_hashes[input_id+"#"+pointer]. Нет лишних полей, дублей, потерянных и висячих ссылок. Не публиковать тела кода и тестов. Приёмка перечня не означает выполнения задач Rust.
