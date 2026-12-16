# Исполнителю документации 6-012 v1.2

**Корректировка E01 и E05.** Поле task обоих документов должно быть ровно M5.10.r000. Все остальные значения E02–E04, хеши записей, исторические ограничения и формы хранения неизменны.

Исправить только generate.py и заново выпустить manifest.json.gz. Эталон заменяет координатор. В генераторе задать литерал M5.10.r000 и проверить соответствие входа. Для декодированного архива единственное допустимое отличие от версии по акту попытки 2 — замена /task с M5.09.r000 на M5.10.r000. Сравнение с прежней публикацией выполняет координатор.

Создать только generate.py и manifest.json.gz в каталоге результата управляющего дерева rust-foundation. Другие изменения сохранять. Тесты, входы, reference, приложение и задания не менять. Из корня один раз выполнить `python3 specs/evidence/rust-m5/6-012/generate.py --output ABS_PATH`. При первой ошибке остановиться. Сверку и тесты выполняет координатор.

Извлекать данные из 16 входов, сверять их хеши и привязки reconciliation. Переиспользовать схему и подход 6-011, изменив поверхность на effect. Генератор самостоятельный, не изменять 6-011. Helper — exports /rows/33,70,101 с суффиксом /methods/0, effects /rows/915 и core /testResults/42.

К. git show по baseline.revision ec718a9f9ea590753fd6c88721eff165a9c8a7b7. Пути ниже относительно packages/core/src. TRANSFORM и EDITOR state.ts 243–265. HOOK plugin/hooks.ts 69–84. TRANSFORM и HOOK дополнительно packages/plugin/src/effect/registration.ts 3–27. RPC rpc.ts 69–89. STREAM bus.ts 735–763. PLUGIN plugin.ts 63–95,145–153,203–253,256–267.

Н. TRANSFORM effects /returnedControls/0,3,4,5. RPC effects /returnedControls/1. HOOK errors /mechanisms/hook-failure-order-and-disposal/evidence/1,2. STREAM и EDITOR пустые n_refs. PLUGIN /boundObservations/0,1 у replacement, /boundObservations/0 у persistence. Только исторические для PLUGIN — failure-cleanup /boundObservations/0…3. SC.WORKTREE отдельно по historical. Новый Original не нужен.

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
