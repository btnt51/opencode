---
title: Добавление и чтение навыков в редакторе
type: chore
created: '2026-12-28'
status: done
baseline_revision: 64ad1209d859d97f174892a2c1cacaeb3daa4fea
product_baseline: 0d31738342def00a1904a02e3fad53814dc753bb
review_loop_iteration: 0
followup_review_recommended: false
context: [specs/rust-m5-agent-context-a76-implementation-v1.0.md]
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

Отдельно подтвердить паритет add, get и list в редакторе навыков через настоящие плагины V2 и исправить обнаруженные расхождения.

## Boundaries & Constraints

Только E6-A8, по одной активной строке на Linux ARM64, с изоляцией M4, раздельными актами и бюджетами. Без update, remove, облака и изменения клиентов.

## I/O & Edge-Case Matrix

|Сценарий|Вход|Результат|Ошибка|
|---|---|---|---|
|Добавление|X,Y, замена X|X второй версии на первом месте, Y сохранён|Нет|
|Поиск|Известный и отсутствующий ID|Текущая запись и undefined|Нет|
|Чтение|Массивы до и после записи|Новый массив с теми же объектами, старый не расширяется|Нет|
|Сбой|Исключение после вставки|Немедленный откат обеих записей, здоровый RPC работает|failed, затем CALL_FAILED|
|Временная область|Выход, ошибка или прерывание|Восстановление исходной версии X, один маркер|Исходная ошибка области сохранена|

</intent-contract>

## Code Map

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts:291,439–447,632,722–732,819–832. Использовать контекст плагина. Сокращённая операция skills.list вне задания.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/skill.ts:26–34, plugin/src/{promise,effect}/skill.ts:6–17, plugin/src/promise/adapter.ts:284–293,503–507, core/src/plugin/host.ts:43,484–497, core/src/skill.ts:122–153,163–175, core/src/state.ts:191–270, core/src/plugin.ts:64–95,201–266, core/test/skill.test.ts:122–154,177–192.
- Н в specs/evidence/ — rust-m0r2-plugin-success/editor-public-v232/map.json.gz#/rows/38–40,98–100, domain-v232/runtime36/result.json и editor-catalog-v232/runtime65/result.json. Области rust-m0r4-plugin-effects/current-public-v232/map.json.gz#/rows/832–834,892–894. Откат и RPC по rust-m5/6-011.skill.list.error/original-03.log и 6-012.skill.list.finalizer/original-02.log. Общий механизм областей по 6-012.agent.transform.scope/original-02/result.json.

## Tasks & Acceptance

Даны плагины указанного режима, когда тестировщик выполняет операцию через CLI в rust/e2e/tests/agent-context/test_aNN.py с aNN*.ts или общей фикстурой, тогда требуются следующие результаты. Реализатор работает только над зарезервированной строкой из context. При расхождении проверяет rust/bridge-host/sdk.ts и main.ts. Координатор ведёт отдельные акты specs/evidence/rust-m5 и счётчик specs/rust-task-attempts.json.

- [x] A65 `M5.09.r.editor.skill.add.transform-order` · add, проверить undefined, копирование и полную замену X, уникальность и порядок.
- [x] A66 `M5.09.r.editor.skill.add.error` · Сбой после подтверждённого add. Проверить вставку через get.
- [x] A67 `M5.10.r.editor.skill.add.scope` · Временный add заменяет X, нормальный выход восстанавливает first.
- [x] A68 `M5.10.r.editor.skill.add.finalizer` · Временный add заменяет X при ошибке и прерывании.
- [x] A69 `M5.09.r.editor.skill.get.transform-order` · get отсутствующего ID, first и second, сравнить идентичность объекта с list.
- [x] A70 `M5.09.r.editor.skill.get.error` · get отсутствующего, существующего и частичного ID перед исключением.
- [x] A71 `M5.10.r.editor.skill.get.scope` · get внутри временной области и в новом callback после выхода.
- [x] A72 `M5.10.r.editor.skill.get.finalizer` · get в обеих аварийных областях и при новом чтении редактора после восстановления.
- [x] A73 `M5.09.r.editor.skill.list.transform-order` · Снимки list до и после добавления и замены, прежний массив не расширяется.
- [x] A74 `M5.09.r.editor.skill.list.error` · list и get подтверждают частичный вклад до исключения.
- [x] A75 `M5.10.r.editor.skill.list.scope` · list внутри и в новом callback после нормального выхода.
- [x] A76 `M5.10.r.editor.skill.list.finalizer` · list в обеих аварийных областях и при новом чтении редактора после восстановления.

## Spec Change Log

## Review Triage Log

### 2026-12-28 — Review pass

12 замечаний, high 0, medium 8, low 2, false 2, maybe-false 0.

- [medium] [patch] Два интервала ожидания допускали задержку до 10 секунд. Общий срок от возврата reload до завершения владельца ограничен пятью секундами.
- [false] [reject] Опрос RPC после статуса не доказывает промежуточный успех ping, но он не обязателен. По plugin.ts:209–249 публикация предшествует очистке. При первом чтении failed RPC уже может быть снят. Проверяются оба результата.
- [medium] [patch] Каталог после регистрации мог скрыть пропажу исходных записей. В A66, A70 и A74 добавлен независимый снимок до обеих регистраций.
- [medium] [patch] В A74 исходный снимок редактора сравнивается с полным каталогом до регистрации и добавленной записью виновника.
- [medium] [patch] Сравнение по элементам могло пропустить лишнюю запись в конце второго массива. Добавлены проверки длины и значений во всех затронутых регистрациях.
- [medium] [patch] В A75 и A76 проверены ранние снимки до вставок и после каждой из них. Прежние массивы не расширяются.
- [medium] [patch] Снимок дочерней задачи мог устареть. В A68, A72 и A76 родитель проверяет каталог и отсутствие маркера перед прерыванием.
- [medium] [patch] A69 зависела от проверок A65. Создана самостоятельная фикстура и отдельные утверждения get.
- [false] [reject] Число вызовов при запуске не фиксируется. Регистрации вызывают пересборку состояния по state.ts:191–270, при управляемом reload проверяется ровно один вызов каждой активной регистрации.
- [low] [patch] В общий журнал внесены ревизии для обоих прогонов. Кандидат и исходная ревизия различены.
- [low] [patch] Аудит намерения также отметил зависимость A69 от A65. Повторный запуск осуществлён с собственной фикстурой.
- [medium] [patch] При ошибке финализатора маркер мог сохраниться. После прерывания проверены Fiber.await и причина, содержащая только прерывание.

## Design Notes

ctx.skill.list() возвращает {location,data} с текущим location.directory. X — {id:"zz-x",name:"X",path:"/tmp/zz-x/SKILL.md",content:"first",description:"initial",autoinvoke:false}. Y имеет ID "aa-y", свой путь и content:"other". В синхронном callback ctx.skill.transform регистрация A добавляет X,Y, B заменяет X записью с content:"second" без прежних необязательных полей. editor.add(skill) даёт undefined и сохраняет копию, editor.get(id) возвращает текущий объект или undefined, editor.list() возвращает новый массив с теми же объектами. Проверять значения и идентичность внутри callback. Сохранять исходные записи, порядок X,Y и уникальность по ID. Проверить полный публичный ответ с каталогом. Отдельный reload() возвращает undefined, журнал [A,B], чтения его не меняют. Снятие B восстанавливает first, повторное снятие журнал и список не меняет. Следующий reload даёт [A], после снятия A — [] и исходный каталог.

Сбой по A54 v1.2 и A58. Виновник первый, здоровый второй. Подтвердить успешный replay счётчиком второго обработчика, приращение 1. Вторая регистрация виновника по сигналу добавляет частичный навык, проверяет его через get и целевой метод, фиксирует результат и бросает исключение. Первое чтение сразу после reload уже без обоих вкладов виновника. Сверить полный ответ и исходный порядок. state.status="failed", state.error="Plugin disabled after skill.transform failed. Check server logs for details.". До 5 секунд ждать CALL_FAILED, допуская промежуточный pong. Здоровый остаётся active, RPC работает. Следующий reload обновляет здоровую запись без дублей. Повторить проверки статусов и RPC.

Временная регистрация B внутри Effect.scoped. Проверить second до выхода, после выхода автоматически восстановить first без dispose. Проверить отсутствие ранних маркеров, однократное закрытие каждой области, сохранение RPC, при reload приращение постоянного callback ровно на 1, временного на 0. Для finalizer проверять отдельно ошибку и прерывание после подтверждения видимости записи.

## Verification

Из rust/e2e выполнить python3 -m unittest discover -s tests/agent-context -p 'test_a*.py' -v и отдельные запуски по ID, убедиться в обнаружении каждого теста. Проверить типы Bun, cargo fmt, check, clippy, build, test, bun run check, M1c, M3 plugin, client, TUI и очистку. Все обязательные проверки и независимое ревью должны пройти.

### Акты E6-A8

Первичные результаты. Итоговые акты пересмотренных строк приведены [ниже](#дополнительные-акты-e6-a8).

- [A65 · M5.09.r.editor.skill.add.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.skill.add.transform-order/attempt-01.json) · 1/14 · `b70cab097e21acb21d9affd304d02dd1d3ebefb9` · add вернул undefined и сохранил копии. Замена X убрала необязательные поля и сохранила позицию. Снятие B восстановило first, снятие A вернуло исходный список.
- [A66 · M5.09.r.editor.skill.add.error](../../../../../specs/evidence/rust-m5/6-011.editor.skill.add.error/attempt-01.json) · 1/14 · `650bdf6aa6d097e7fb07267de5c3250a0b35c2c0` · Добавление подтверждено через get до исключения. Первое чтение уже без вкладов виновника, здоровый RPC и обновление сохранены.
- [A67 · M5.10.r.editor.skill.add.scope](../../../../../specs/evidence/rust-m5/6-012.editor.skill.add.scope/attempt-01.json) · 1/14 · `f2a4a40927694268986324a01b27d17d49e7d1e1` · В области временная версия X без прежних полей. После выхода исходная версия, reload повторяет только постоянный обработчик.
- [A68 · M5.10.r.editor.skill.add.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.skill.add.finalizer/attempt-01.json) · 1/14 · `38abcf5c760839e736fbe17360f3a054b531eb71` · После ошибки и прерывания восстановлена первая версия X. Повторяет только постоянный обработчик, маркеры однократны.
- [A69 · M5.09.r.editor.skill.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.skill.get.transform-order/attempt-02.json) · 2/14 · `c043bf8c658a04ceaba845107aa180ade4a71432` · Отдельный запуск A65 проверил undefined, first и second, идентичность get и list.
- [A70 · M5.09.r.editor.skill.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.skill.get.error/attempt-01.json) · 1/14 · `53954efe14ea2881091ea5b5826afefc1b4ccac8` · Отсутствующий ID дал undefined, существующая и частичная записи видны через get до исключения. Первый список после сбоя восстановлен.
- [A71 · M5.10.r.editor.skill.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.skill.get.scope/attempt-01.json) · 1/14 · `e384366843eb64278adeedc47894612ba59bec44` · get возвращает second внутри временной области. Новый callback после выхода видит first и прежний Y, объекты совпадают с list.
- [A72 · M5.10.r.editor.skill.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.skill.get.finalizer/attempt-01.json) · 1/14 · `8d2962047ce5ed0c21c6a8f01da34b9d2960cacb` · После ошибки и прерывания новый обработчик через get видит first. Счётчики и маркеры подтверждают снятие временных регистраций.
- [A73 · M5.09.r.editor.skill.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.skill.list.transform-order/attempt-01.json) · 1/14 · `1893a6f7ff4e3041ebcc077d5722e45198234349` · Старые массивы сохранили длину и значения, новые вернули текущие объекты в порядке вставки.
- [A74 · M5.09.r.editor.skill.list.error](../../../../../specs/evidence/rust-m5/6-011.editor.skill.list.error/attempt-01.json) · 1/14 · `533a9612378b79fb202ef7c9fc9652896b7da831` · list и get вернули один объект частичного навыка. После исключения вклад исчез при первом чтении, здоровый RPC сохранился.
- [A75 · M5.10.r.editor.skill.list.scope](../../../../../specs/evidence/rust-m5/6-012.editor.skill.list.scope/attempt-01.json) · 1/14 · `db6a969f7000b2130886c39d30ce9e9398dfcf4b` · Снимок до замены неизменен. После выхода новый обработчик видит исходную запись на прежней позиции.
- [A76 · M5.10.r.editor.skill.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.skill.list.finalizer/attempt-01.json) · 1/14 · `ffdae9192f572a79d5dc4e16e3f9fd1e9af8f724` · Временные снимки сохранили прежние значения. Новый callback после ошибки и прерывания получил first и Y в исходном порядке.

### Проверки кандидата

[Журнал проверок](../../../../../specs/evidence/rust-m5/e6-a8-checks.json) для первичной продуктовой ревизии `ffdae9192f572a79d5dc4e16e3f9fd1e9af8f724`. Rust fmt, check, clippy, build, 273 теста прошли, 11 ignored. Типы моста, фикстур и bun run check прошли, 35 задач из кеша. В изоляции прошли M1c 21, M3 plugin 2, клиент 5, TUI 4 и 79 тестов agent-context без пропусков. Все 12 новых идентификаторов найдены по одному разу. В первом прогоне A69 повторяла сценарий A65. В итоговом прогоне она независима.

Строки матрицы подтверждены для add в A65–68, get в A69–72, list в A73–76. Ошибки проверены в A66, A70, A74. Временные регистрации проверены в A67–68, A71–72, A75–76. Для значений использованы закреплённый код и наблюдения M0. Для завершения владельца применены наблюдения E6-A7, для прерывания регистрации общий механизм A15. Новых запусков Original не требовалось.

### Дополнительные акты E6-A8

- [A65 · M5.09.r.editor.skill.add.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.skill.add.transform-order/attempt-02.json) · 2/14 · `3869cde768899f90de5090efcd431ef6cc8bd8f0` · Оба обработчика проверили равенство длины, значений и ссылок в последовательных чтениях.
- [A66 · M5.09.r.editor.skill.add.error](../../../../../specs/evidence/rust-m5/6-011.editor.skill.add.error/attempt-02.json) · 2/14 · `8b2d32134fa8cbcc7d3a2b4a77a1014e33ed8052` · Проверен полный исходный каталог и общий срок 5 секунд для чтения, статуса, снятия RPC и завершения.
- [A67 · M5.10.r.editor.skill.add.scope](../../../../../specs/evidence/rust-m5/6-012.editor.skill.add.scope/attempt-02.json) · 2/14 · `af6c2247bcbb2978f172b0dc5b9ad8b3ae03a1ff` · Постоянный и временный обработчики сравнили длину, значения и ссылки двух массивов.
- [A68 · M5.10.r.editor.skill.add.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.skill.add.finalizer/attempt-02.json) · 2/14 · `9ec3bf2cf35c3c360920d16507576c0c1b4fd758` · Родитель увидел временную версию до прерывания. Завершение содержит только прерывание, без сбоя финализатора.
- [A69 · M5.09.r.editor.skill.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.skill.get.transform-order/attempt-03.json) · 3/14 · `7ad2541014d78cbfb86cc06b2750a0ae0e83c29f` · Самостоятельные плагин и тест A69 проверили get отсутствующего ID, first, second, ссылки и восстановление без зависимости от A65.
- [A70 · M5.09.r.editor.skill.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.skill.get.error/attempt-02.json) · 2/14 · `cdcd92b34cf0899868a225649229237bcbe8f4bc` · До регистраций отсутствуют тестовые ID. После ошибки каталог соответствует исходному с сохранением здорового навыка.
- [A71 · M5.10.r.editor.skill.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.skill.get.scope/attempt-02.json) · 2/14 · `6b98a3a0e5338a560ae032ca304e36b6d541203c` · Все три обработчика подтвердили равенство длины, значений и ссылок в последовательных чтениях.
- [A72 · M5.10.r.editor.skill.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.skill.get.finalizer/attempt-02.json) · 2/14 · `560c1f1ecab27292277a79ea0897377a8f771c7c` · Родитель подтвердил замену перед прерыванием. Причина завершения только прерывание. Все повторные массивы полностью совпали.
- [A74 · M5.09.r.editor.skill.list.error](../../../../../specs/evidence/rust-m5/6-011.editor.skill.list.error/attempt-02.json) · 2/14 · `8f89788e83771433626b40fa3d7dc9654cbf1da7` · До вставки список содержит исходный каталог и запись виновника. Частичная вставка не меняет прежний снимок, после сбоя откат подтверждён.
- [A75 · M5.10.r.editor.skill.list.scope](../../../../../specs/evidence/rust-m5/6-012.editor.skill.list.scope/attempt-02.json) · 2/14 · `5c21212ee19440191634ee9688cc873310907461` · Снимки до вставок, после X и после Y проверены повторно. Старые массивы сохранили длину и значения.
- [A76 · M5.10.r.editor.skill.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.skill.list.finalizer/attempt-02.json) · 2/14 · `1a6337e19ac12a6042ad2116ba37901292cb0804` · Снимки до и после вставок сохранены. Родитель прочитал живой каталог, завершение дочерней задачи содержит только прерывание.
## Auto Run Result

Приняты 12 строк E6-A8 на Linux ARM64. В 23 продуктовых коммитах добавлены тесты и плагины в rust/e2e/tests/agent-context. В test_a65.py–test_a76.py проверены публичные вызовы CLI, в a65*.ts–a76*.ts реализованы сценарии плагинов, skill_editor_failure.py проверяет отключение и восстановление. Изменения кода моста не потребовались. В управляющей ветке обновлены журнал эпика, родительская спецификация, статусы и счётчик. В specs/evidence/rust-m5 сохранены акты и общий журнал проверок, в specs — парные задания.

После независимых построчных ревью выполнены четыре проверки BMAD. Исправлены 8 средних и одно низкое замечание после группировки повторного указания на зависимость A69. Два замечания отклонены с обоснованиями в журнале. Отложенных нет. Уточнения прошли независимые повторные ревью. Дополнительный проход не рекомендован, конкретных непроверенных рисков в исправленных сценариях не выявлено.

Окончательная продуктовая ревизия `1a6337e19ac12a6042ad2116ba37901292cb0804`. После исправлений повторно прошли все 79 тестов agent-context, M1c 21, M3 plugin 2, клиент 5, TUI 4, проверки Cargo, типы моста, типы изменённых фикстур и bun run check. Первичный прогон сохранён в initial общего журнала. Использовано 24 попытки по 12 независимым бюджетам. Активных попыток нет. Следующий раздел E6-A9.

Наблюдения относятся к указанным версиям и тестовым плагинам V2. Прерывание проверено для области регистрации. Сам редактор действует внутри синхронного обработчика. Время очистки ограничено тестом и не устанавливает гарантию длительности для других окружений.
