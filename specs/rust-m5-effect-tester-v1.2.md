# Проверяющему 6-012 v1.2

**Корректировка E01 и E05.** Поле task обоих документов должно быть ровно M5.10.r000. Все остальные значения E02–E04, хеши записей, исторические ограничения и формы хранения неизменны.

Менять только свой прежний тест в tests/. В валидаторе независимо проверить буквальное значение M5.10.r000 и в manifest, и в reference. Обязательно отклонить согласованную пару копий с неверным task=M5.09.r000. Сравнения полей между собой недостаточно. Сохранить все проверки и два вызова CLI. Сначала прислать план.

Только tests/ в каталоге результата. Читать лишь публичные reference.json и manifest.json.gz, разрешено переиспользовать собственный тест и публичное задание Promise v1.1. Первичные материалы, генератор и исходники не читать. Набор запускается из каталога результата командой `python3 -m unittest discover -s tests -p 'test_*.py' -v`. Запуски тестов выполнит координатор.

Дважды вызвать через CLI `python3 generate.py --output ABS_PATH` с отдельными временными файлами. Проверить exit 0 и совпадение обоих файлов с публикацией. На копиях данных подтвердить, что проверка обнаруживает удаление и добавление методов и задач, потерю связей scope, alias и механизма, изменение статуса или хеша. Проверять структуру, хеши, числа, сортировку и адреса по E01–E05.

## Публичный контракт 6-012 / M5.10.r000 v1.2

Каталог — `specs/evidence/rust-m5/6-012/`. Вход reference.json, SHA-256 `5c1076d95fff76833cae5662b9075454b78bd700f5bd756ebf043869a5bdf89d`. Выход manifest.json.gz. Точные верхние ключи

```text
schema_version task baseline historical inputs callables helpers mechanisms controls scenarios scope_cases tasks counts
```

**E01–E03.** Схема и правила Promise v1.1 применяются к Effect, включая форму ref/case, подсчёт и сортировку. Домены по первому сегменту, префикс editor. у редактора. Метод — остаток, для rpc метка $call. 104 context:effect.PATH и 60 callback-editor:effect.PATH. По две задачи M5.10.r.DOMAIN.METHOD.scope и M5.10.r.DOMAIN.METHOD.finalizer. Всего 328. Отдельно @opencode/plugin/effect:Plugin.define с тремя alias_refs, effects_ref и normal_ref. Заголовок с inputs соответствует reference, counts равны expected_counts. У методов 890 cases (распределение callable_case_counts), у общих механизмов, контролей и сценария 36 вложенных случаев. Общая ссылка может встречаться у разных владельцев, отдельные виды свидетельств могут отсутствовать.

**E04.** К каждому callable добавлены lifetime_case_ids=["SC.PLUGIN"] и scope={kind,owner_ids,case_ids}. Для 19 регистраций kind=registration, для одного event.subscribe kind=stream. В owner_ids собственный ID, в case_ids ровно один ID из таблицы. Для 60 редакторов kind=enclosing-transform, владелец один context transform с самым длинным совпадающим доменным префиксом. Отдельного финализатора у редактора нет. Остальные 84 context, включая worktree.create и фабрику rpc, имеют kind=none и два пустых массива.

Шесть scope_cases {id,completion,finalizer,k_refs,n_refs,historical_n_refs}.

```text
SC.TRANSFORM registration-returned remove-transform-and-invalidate
SC.HOOK registration-returned remove-hook
SC.RPC registration-returned withdraw-registration
SC.STREAM stream-consumer-ends release-subscription
SC.EDITOR callback-returns enclosing-transform-only
SC.PLUGIN activation-or-shutdown scoped-plugin-cleanup
```

Первые три соответствуют 13 transform, пяти hook и rpc.register. K-ref {revision,path,sha256,line_start,line_end} содержит хеш целого файла, границы включительны, сортировка по (path,line_start). N-ref обычный. Исторические N-ссылки только у SC.PLUGIN. SC.WORKTREE в historical.scope_cases относится к старой версии Promise. Текущие наблюдения ручного dispose не подтверждают автоматическое завершение scope. Dispose — значение Effect. Общий сценарий не засчитывает новое исполнение отдельных методов.

**E05.** Все шесть прежних коллекций и scope_cases сверяются с record_hashes по ID. Проверить все обычные ссылки по field_hashes. Канонический JSON UTF-8 по json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False), хеши без LF. Файл содержит JSON с одним LF, gzip level 9, mtime 0, пустое имя. Публикация не подтверждает выполнение задач Rust.
