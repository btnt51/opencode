---
title: Просмотр и перезагрузка провайдеров
type: chore
created: '2026-12-28'
status: done
baseline_revision: 445394ff07d1dcf7753f94a7ca5125cfac2cf265
product_baseline: d6694354431905fd85c74b8d3962a29eec655ec9
review_loop_iteration: 0
followup_review_recommended: false
context: [specs/rust-m5-model-context-d12-implementation-v1.1.md]
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

Отдельно подтвердить паритет get, list и reload провайдеров через настоящие плагины V2 и исправить обнаруженные расхождения.

## Boundaries & Constraints

Только E6-D1, по одной активной строке на Linux ARM64, с изоляцией M4, раздельными актами и бюджетами. Без облака и изменения клиентов.

## I/O & Edge-Case Matrix

|Сценарий|Вход|Результат|Ошибка|
|---|---|---|---|
|Поиск|enabled и disabled|Полные Info обоих провайдеров|У отсутствующего ID Provider not found|
|Чтение|Обе записи|В списке только доступная, исходные записи сохранены|Ошибка get не мешает чтению|
|Перезагрузка|Два обработчика и снятие по одному|Порядок A,B затем B, затем пусто|Нет|
|Сбой|Исключение после вставки|Откат обоих вкладов, здоровый RPC работает|failed, затем CALL_FAILED|
|Владелец|Успешное чтение или ошибка отсутствия|Нет преждевременной очистки, один маркер при закрытии|Нет|

</intent-contract>

## Code Map

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts и main.ts передают плагину контекст SDK, проверять ctx.provider.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/provider.ts:9,120–134, plugin/src/effect/provider.ts:6–36, core/src/plugin/host.ts:202–230, core/src/provider.ts:399–400,469–493,518–519, core/src/state.ts:191–270, core/src/plugin.ts:64–95,201–249.
- Н в specs/evidence/ — rust-m0r2-plugin-success/server-registry-v232/runtime50/result.json, domain-v232/runtime36/result.json. Отключение и очистка общего реестра по M0r3 registry-17, replacement-instructions-v232 и M0r4 failure-cleanup. Не выдавать их за прямые наблюдения сбоя provider при повторе.

## Tasks & Acceptance

Даны плагины указанного режима, когда тестировщик выполняет операцию через CLI в rust/e2e/tests/model-context/test_dNN.py с dNN*.ts или общей фикстурой, тогда требуются следующие результаты. Реализатор работает только над зарезервированной строкой из context. При расхождении проверяет rust/bridge-host/sdk.ts и main.ts. Координатор ведёт отдельные акты specs/evidence/rust-m5 и счётчик specs/rust-task-attempts.json.

- [x] D01 `M5.09.r.provider.get.transform-order` · get возвращает точные записи обоих провайдеров.
- [x] D02 `M5.09.r.provider.get.error` · Ошибка отсутствующего ID, затем успешные get и list.
- [x] D03 `M5.10.r.provider.get.scope` · Оба результата get без закрытия владельца.
- [x] D04 `M5.10.r.provider.get.finalizer` · Успешные get, ошибка отсутствующего ID, повтор get и финализация.
- [x] D05 `M5.09.r.provider.list.transform-order` · list показывает только доступные записи.
- [x] D06 `M5.09.r.provider.list.error` · После отказа get немедленно проверить list и повтор get.
- [x] D07 `M5.10.r.provider.list.scope` · Полный list без закрытия владельца.
- [x] D08 `M5.10.r.provider.list.finalizer` · Повтор list и отключение виновника при сбое преобразования.
- [x] D09 `M5.09.r.provider.reload.transform-order` · Управляемый повтор двух обработчиков и поочерёдное снятие.
- [x] D10 `M5.09.r.provider.reload.error` · Ошибка преобразования при reload с сохранением здорового провайдера.
- [x] D11 `M5.10.r.provider.reload.scope` · Порядок reload и снятие без закрытия владельца.
- [x] D12 `M5.10.r.provider.reload.finalizer` · Управляемый повтор, затем сбой преобразования, изоляция и очистка.

## Spec Change Log

## Review Triage Log

### 2026-12-28 — Review pass

16 замечаний, high 0, medium 9, low 4, false 3, maybe-false 0.

- [medium] [patch] Проверки только через list пропускали доступный по ID вклад. В D08, D10 и D12 после каждого reload проверены точные ошибки обоих get.
- [medium] [patch] D10 теряла результат reload. Оба результата проверены на undefined, в D08 выполнена такая же проверка.
- [medium] [patch] Снятие A теперь добавляет в журнал ровно B, остальные снятия не меняют журнал. Проверено отдельно от reload.
- [medium] [patch] В D04 проверен тип Error до сравнения точного сообщения.
- [medium] [patch] В Effect полные ответы сверяются до кодирования RPC. При сбое используется независимый снимок до регистрации первого плагина.
- [false] [reject] Успех ping после failed допустим до завершения асинхронного закрытия по plugin.ts и rpc.ts. Снятие проверяется в пределах общего срока, затем повторно без ожидания.
- [low] [patch] Обработчик перехватывает только отказ соответствующего вызова. Драйвер возвращает AssertionError, точное сообщение с кодом проверяется от начала до конца без изменения старых тестов.
- [low] [reject] Изменение раздела Verification самой спецификации исключено правилами ревью. В журнале и публичных заданиях приведена команда с PYTHONPATH=tests/agent-context.
- [low] [patch] Добавлены команды и журналы неуспешных проверок. Точные байты первоначальных незакоммиченных фикстур не сохранены. Повторить их буквально по одному журналу нельзя.
- [low] [patch] В актуальных заданиях v1.2 и v1.3 дополнения к R2 имеют собственные суффиксы. В исторических версиях сохранено первоначальное написание.
- [false] [reject] context выбирает задание только зарезервированной строки. По каждой строке в акте указаны обе версии заданий с хешами.
- [false] [reject] Журнал изменения спецификации предназначен для возврата bad_spec. D08 уточняла задание и проверку уже заданной очистки. Причина и источник счётчика указаны в проверках кандидата и актах.
- [medium] [patch] Проверка покрытия отдельно указала на потерю результата Promise reload. D10 сверяет оба значения.
- [medium] [patch] Повторное замечание о доступности исключённых ID закрыто проверкой get.
- [medium] [patch] Повторное замечание о результате D10 закрыто проверкой undefined.
- [medium] [patch] Аудит разделил отказы методов и сбой преобразования. Для D08, D10 и D12 явно проверен успешный результат reload при отключении виновника. Для list собственного отказа нет, D06 проверяет немедленное чтение после ошибки get.

## Design Notes

Сохранить полный исходный ctx.provider.list() формы {location,data} с текущим location.directory. В синхронном callback ctx.provider.transform использовать editor.add({info:{id,name,activation,package:""},models:[]}) с уникальными ID для enabled и disabled. get({providerID}) находит обе записи по отдельности. list() содержит активную ровно раз, отключённую исключает. Сверить полные Info и {location,data}, неизменность исходных записей, два чтения без повторного вызова callback. Порядок чтений свободный. У отсутствующего ID get возвращает ошибку с сообщением Provider not found: <id>. Отдельного отказа list нет. Сразу после ошибки проверить полный list и доступность обоих get. reload() даёт undefined. Вести журнал двух неизменяющих callback. При явном reload оба повторяются ровно по разу в порядке регистрации, после снятия первого только второй, после снятия обоих никто. Отделять журнал каждого reload от вызовов при снятии, повторное снятие не меняет журнал. Полный список неизменен. Promise await registration.dispose(), Effect yield* registration.dispose. Число вызовов setup не фиксировать.

Открыть [сбойный, здоровый] одного режима. Сохранить исходный каталог до регистраций. Проверить обе записи и RPC до ошибки, отсутствие ранней очистки. Первый по команде при следующем применении добавляет частичную запись, подтверждает через editor.get(id)?.provider, фиксирует наблюдение и бросает исключение. Здоровый вызывает reload успешно, сразу читает каталог без обоих вкладов первого, затем ctx.plugin.list().data по ID первого, state.status="failed", state.error содержит provider.transform. RPC первого даёт CALL_FAILED. Повторный reload не восстанавливает его вклады и RPC, сохраняет здоровые get/list/RPC. Однократная асинхронная очистка первого с ограниченным ожиданием, здорового только при закрытии. Перепроверить оба маркера.
## Verification

Из rust/e2e выполнить python3 -m unittest discover -s tests/model-context -p 'test_d*.py' -v и отдельные запуски по ID, убедиться в обнаружении каждого теста. Проверить типы Bun, cargo fmt, check, clippy, build, test, bun run check, M1c, M3 plugin, client, TUI и очистку. Все обязательные проверки и независимое ревью должны пройти.

### Акты E6-D1

Первичные результаты. Итоговые акты пересмотренных строк приведены [ниже](#дополнительные-акты-e6-d1).

- [D01 · M5.09.r.provider.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.provider.get.transform-order/attempt-02.json) · 2/14 · `266a6d0397c89f976d8afdffb0df73868d25a042` · get вернул обе полные записи. list исключил отключённую. Каждое чтение сохранило прежний счётчик.
- [D02 · M5.09.r.provider.get.error](../../../../../specs/evidence/rust-m5/6-011.provider.get.error/attempt-01.json) · 1/14 · `040fd6424fe7fcaf01dc9e68575feef18ecc251b` · Два отказа с точным сообщением, сразу после каждого полный list и обе записи get. Счётчик не меняется.
- [D03 · M5.10.r.provider.get.scope](../../../../../specs/evidence/rust-m5/6-012.provider.get.scope/attempt-01.json) · 1/14 · `348c54f6b6987b91869376d32d94c98f47034435` · Оба get доступны. Два чтения не меняют счётчик. Финализатор владельца один раз при закрытии.
- [D04 · M5.10.r.provider.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.get.finalizer/attempt-01.json) · 1/14 · `209eb451d01d16b436628ad7acc9df109f201e97` · После ошибки сохранились оба get и полный список, владелец закрыт один раз при dispose.
- [D05 · M5.09.r.provider.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.provider.list.transform-order/attempt-01.json) · 1/14 · `a7fc1ce4db26cafba3e0be6a7bd9127662f11eba` · Два list и повтор после get сохранили исходные записи и единственную активную запись без отключённой.
- [D06 · M5.09.r.provider.list.error](../../../../../specs/evidence/rust-m5/6-011.provider.list.error/attempt-01.json) · 1/14 · `248aae4181c5b61b583de5cec43dc7772ac8f9ae` · До и после ошибки get полный список неизменен. Оба get доступны, счётчик стабилен.
- [D07 · M5.10.r.provider.list.scope](../../../../../specs/evidence/rust-m5/6-012.provider.list.scope/attempt-01.json) · 1/14 · `e9a0e810f6a03dfe018ace70ce0e8f788cb59dde` · Список в Effect сохранил доступные записи до и после get. Один маркер владельца после dispose.
- [D08 · M5.10.r.provider.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.list.finalizer/attempt-02.json) · 2/14 · `0b17f265dcc319ea654ec4142ca110ee624f366c` · После отключения счётчик N+2, затем N+3 после успешного reload. Список восстановлен сразу, маркеры однократны. Дельты эталона по коду.
- [D09 · M5.09.r.provider.reload.transform-order](../../../../../specs/evidence/rust-m5/6-011.provider.reload.transform-order/attempt-01.json) · 1/14 · `a7577ad8cd1c062cd3fdd5a0dc96ae86181cff6c` · После снятия первого остаётся B, после обоих ни одного. Журналы снятия отделены от reload, каталог неизменен.
- [D10 · M5.09.r.provider.reload.error](../../../../../specs/evidence/rust-m5/6-011.provider.reload.error/attempt-01.json) · 1/14 · `7972d6f32baf6422638e0961d877aee3b6acbf4d` · Частичный вклад исключён сразу. После отключения здоровый обработчик N+2, затем N+3, оба владельца закрыты однократно.
- [D11 · M5.10.r.provider.reload.scope](../../../../../specs/evidence/rust-m5/6-012.provider.reload.scope/attempt-01.json) · 1/14 · `6458575d7b1d74770084696dd7d74415779e331d` · Порядок A,B затем B, затем пусто. Повторное снятие без эффектов. Маркер владельца только при закрытии.
- [D12 · M5.10.r.provider.reload.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.reload.finalizer/attempt-01.json) · 1/14 · `363ddd96e3dcabcc425d2073d559b0d66213f0dd` · Два независимых теста. Порядок A,B затем B, затем пусто. При сбое немедленный откат, N+2 и N+3, владельцы закрыты по одному разу.

### Проверки кандидата

[Журнал проверок](../../../../../specs/evidence/rust-m5/e6-d1-checks.json) и [архив вывода](../../../../../specs/evidence/rust-m5/e6-d1-logs.tar.gz) для первичной продуктовой ревизии `363ddd96e3dcabcc425d2073d559b0d66213f0dd`. На неизменном коде моста прошли fmt, check, clippy, build, 273 теста Rust, 11 ignored. Типы моста, фикстур и bun run check прошли, 35 задач из кеша. В изоляции прошли M1c 21, M3 plugin 2, клиент 5, TUI 4 и 13 тестов model-context без пропусков. D12 включает два отдельных процесса. Фикстуры проверены с настройками пакетов plugin и ai, включая noUncheckedIndexedAccess=false.

Поиск и ошибку отсутствующего ID проверяют D01–04, фильтрацию D05–08, повтор D09–12, изоляцию ошибки преобразования D08, D10 и D12. Наблюдаемые вызовы Rust при отказе подтверждают два прохода из state.ts и plugin.ts. При первом чтении после сбоя счётчик может вырасти на 1 или 2. После завершения отключения приращение равно 2, после следующего reload равно 3. Эти числа выведены из кода эталона и проверены на Rust. Отдельный замер Original для отказа provider не проводился.

### Дополнительные акты E6-D1

- [D03 · M5.10.r.provider.get.scope](../../../../../specs/evidence/rust-m5/6-012.provider.get.scope/attempt-02.json) · 2/14 · `38a4a1102c1859acc64faf197d271529afa72b88` · Полные ответы get и list проверены до кодирования RPC, включая project и все исходные поля.
- [D04 · M5.10.r.provider.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.get.finalizer/attempt-02.json) · 2/14 · `8ce2ed2fa77bb8854004650a8248237dedd6c92f` · Ошибка является Error с точным сообщением, полные get и list проверены до кодирования.
- [D07 · M5.10.r.provider.list.scope](../../../../../specs/evidence/rust-m5/6-012.provider.list.scope/attempt-02.json) · 2/14 · `a6091e1fc31b61c86b52624acd5e8c5537dcf2ef` · До кодирования RPC проверены все исходные записи и полное location с project.
- [D08 · M5.10.r.provider.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.list.finalizer/attempt-06.json) · 6/14 · `e6ac782facb0407408cc6a56b5ad39a71ccbf2e1` · Единый снимок до регистрации, оба ID недоступны после каждого reload, результат undefined, точный CALL_FAILED.
- [D09 · M5.09.r.provider.reload.transform-order](../../../../../specs/evidence/rust-m5/6-011.provider.reload.transform-order/attempt-02.json) · 2/14 · `029a9a45866b49c27fc8aa850a43dcad05508543` · Первое снятие A добавляет ровно B. Остальные снятия не меняют журнал.
- [D10 · M5.09.r.provider.reload.error](../../../../../specs/evidence/rust-m5/6-011.provider.reload.error/attempt-02.json) · 2/14 · `98554340c343146d6c764c29b13e553bb56509d5` · Оба reload дали undefined, оба удалённых ID отсутствуют по get после каждого list. Проверен точный отказ RPC.
- [D11 · M5.10.r.provider.reload.scope](../../../../../specs/evidence/rust-m5/6-012.provider.reload.scope/attempt-02.json) · 2/14 · `f616a098463c9a8f8127c0f9ed406636fccbd4c7` · Полный каталог и location проверены до кодирования RPC. Первое снятие повторяет только B, остальные без вызовов.
- [D12 · M5.10.r.provider.reload.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.reload.finalizer/attempt-02.json) · 2/14 · `d1809dccd0c8516344e4b5a8995b5ef09bcab637` · Два сценария подтвердили журнал снятия, полные ответы, недоступность обоих ID и однократное закрытие владельцев.
## Auto Run Result

Приняты 12 строк E6-D1 на Linux ARM64. В 20 продуктовых коммитах добавлены тесты и плагины в rust/e2e/tests/model-context. В test_d01.py–test_d12.py проверены публичные вызовы CLI, в d01*.ts–d12*.ts реализованы сценарии плагинов. Изменения кода моста не потребовались. В управляющей ветке обновлены журнал эпика, родительская спецификация, статусы и счётчик. В specs/evidence/rust-m5 сохранены акты и общий журнал проверок, в specs — парные задания.

После независимых построчных ревью выполнены четыре проверки BMAD. После группировки повторов исправлены 5 средних и 3 низких замечания с ограничением по промежуточным версиям тестов. Четыре замечания отклонены по причинам, указанным в журнале. Отложенных нет. Уточнения прошли независимые повторные ревью. Дополнительный проход не рекомендован, конкретных непроверенных рисков в исправленных сценариях не выявлено.

Окончательная продуктовая ревизия `d1809dccd0c8516344e4b5a8995b5ef09bcab637`. После исправлений повторно прошли все 13 тестов model-context, M1c 21, M3 plugin 2, клиент 5, TUI 4, проверки Cargo, типы моста, типы изменённых фикстур и bun run check. Первичный прогон сохранён в initial общего журнала. Использовано 25 попыток по 12 независимым бюджетам. Активных попыток нет. Следующий раздел E6-D2.

Наблюдения относятся к указанным версиям и тестовым плагинам V2. Прямой замер Original для сбоя provider не выполнялся. Для неудачных попыток сохранены вывод, команды и базовые ревизии. Промежуточные незакоммиченные варианты тестов отдельно не сохранены. При переходе на типизированные каталоги в D08 исчезли отказы RPC. Причину отказа передачи полного объекта через Schema.Unknown отдельно не изолировали.
