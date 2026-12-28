---
title: Чтение и преобразование навыков
type: chore
created: '2026-12-28'
status: done
baseline_revision: fbd08efb432e9f722b6ada456916a294a060644b
product_baseline: dfb176679ed6b282b1bdc6a56c969e65571d0dda
review_loop_iteration: 0
followup_review_recommended: false
context: [specs/rust-m5-agent-context-a64-implementation-v1.0.md]
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

Для операций навыков пока нет отдельных актов паритета. Проверить чтение, перезагрузку и регистрацию через неизменённые плагины V2 и исправить выявленные расхождения.

## Boundaries & Constraints

Только E6-A7, одна активная строка, Linux ARM64, изоляция M4. Без облака, исполнения навыков и изменения клиентов. Пробелы в наблюдениях устранять точечно по политике Original.

## I/O & Edge-Case Matrix

|Сценарий|Вход|Результат|Ошибка|
|---|---|---|---|
|Чтение|Навык без описания|Полные поля в исходном порядке|Нет|
|Повтор|Два преобразования|Вызовы A,B без дублей|Нет|
|Снятие|Снять B, затем A|Остаётся A, затем исходный каталог|Нет|
|Сбой|Исключение после добавления|Удалены вклады виновника, здоровый RPC работает|failed, RPC виновника CALL_FAILED|

</intent-contract>

## Code Map

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts:291,439–447,632,722–732,819–832 и main.ts:411–412. Плагинный контекст получает домен навыков SDK. Отдельная операция skills.list возвращает сокращённые записи вне задания.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/skill.ts:26–34, protocol/src/groups/skill.ts:9–12, plugin/src/{promise,effect}/skill.ts:6–17, plugin/src/promise/adapter.ts:503–507, core/src/plugin/host.ts:484–497, core/src/skill.ts:122–175, core/src/state.ts:191–270, core/src/plugin.ts:65–75, core/test/skill.test.ts:122–154.
- Н — specs/evidence/rust-m0r2-plugin-success/domain-v232/{qualification.json,runtime36/result.json#/gates/0,fixture34.ts.gz:176–200,444–468}. Приняты чтение, повторное применение и снятие в обоих режимах. Сбой навыка этим наблюдением не подтверждён.

## Tasks & Acceptance

Даны плагины указанного режима, когда тестировщик проверяет метод через CLI в rust/e2e/tests/agent-context/test_aNN.py с aNN*.ts или общей фикстурой, тогда требуется следующий результат. Реализатор работает только над зарезервированной строкой из context и меняет только указанные файлы моста при расхождении. Координатор ведёт отдельные акты specs/evidence/rust-m5 и счётчик specs/rust-task-attempts.json.

- [x] A53 `M5.09.r.skill.list.transform-order` · Два чтения без повторного вызова, reload и снятие по A53-R1–R3
- [x] A54 `M5.09.r.skill.list.error` · После сбоя два чтения без вкладов виновника
- [x] A55 `M5.10.r.skill.list.scope` · Как A53 через Effect с одним закрытием
- [x] A56 `M5.10.r.skill.list.finalizer` · Два чтения перед сбоем, однократная очистка
- [x] A57 `M5.09.r.skill.reload.transform-order` · После очистки журнала reload вызывает A,B по разу, затем только A, затем никого
- [x] A58 `M5.09.r.skill.reload.error` · Вызвавший сбой reload успешен, повторный тоже
- [x] A59 `M5.10.r.skill.reload.scope` · A57 через Effect и позднее закрытие владельца
- [x] A60 `M5.10.r.skill.reload.finalizer` · Успешный reload, затем сбой и очистка
- [x] A61 `M5.09.r.skill.transform.transform-order` · A,B по порядку, повторно снять B, затем A, сверить список
- [x] A62 `M5.09.r.skill.transform.error` · Успешное применение, затем исключение в callback
- [x] A63 `M5.10.r.skill.transform.scope` · A61 с yield* registration.dispose и откатом при выходе из временной области
- [x] A64 `M5.10.r.skill.transform.finalizer` · Ошибка и прерывание временных областей после видимости вклада, снятие и один маркер каждой области

## Spec Change Log

## Review Triage Log

### 2026-12-28 — Review pass

13 замечаний, high 0, medium 9, low 3, false 1, maybe-false 0.

- [low] [patch] Относительные импорты Original зависят от stage.py. В акты добавлена воспроизводимая команда подготовки и запуска.
- [medium] [patch] Original регистрировал здорового первым. В обоих наблюдениях проверен тот же порядок, что у CLI, с виновником первым.
- [medium] [patch] В Promise после восстановления недоставало повторной проверки RPC. Обе версии проверяют также статусы владельцев.
- [medium] [patch] Прежнее содержимое не доказывало первый повтор в A58 и A60. Проверены счётчики.
- [medium] [patch] A64 допускала пропуск всей перезагрузки. Добавлен счётчик постоянного обработчика.
- [medium] [patch] A64 не исключала раннее завершение. Проверено отсутствие маркеров внутри временных областей.
- [low] [patch] Подсчёт совпадений целого объекта пропускал повтор ID. В A53 и A55 проверена уникальность по ID.
- [medium] [patch] A61 и A63 теряли историю при сбросе. Журнал сравнивается непосредственно вокруг второго снятия.
- [medium] [patch] Ожидание очистки скрывало первый результат чтения. В A54, A56, A58, A60 и A62 список проверен сразу после возврата reload.
- [low] [reject] Замена обозначения NN в самой спецификации исключена правилами ревью. Точные команды и число обнаруженных тестов приведены в журнале проверок.
- [medium] [patch] Маркер после add мог появиться без вставки. Перед ним проверена возвращённая редактором запись.
- [medium] [patch] Повторное замечание о пропущенном reload в A64 закрыто проверкой постоянного обработчика.
- [false] [reject] Собственный отказ и финализатор list отсутствуют. skill.ts:173–175 возвращает значения текущего состояния, а в перечне Effect область list имеет вид none и SC.PLUGIN. Проверка последствий ошибки через list и завершения владельца соответствует строкам.

## Design Notes

Для сбоя при replay у виновника две регистрации, вторая бросает после записи. Проверить Plugin disabled after skill.transform failed. Check server logs for details., однократное закрытие и сохранение здорового вклада. Для каждого Effect сверить применимость прерывания по перечню.

## Verification

Из rust/e2e запускать python3 -m unittest discover -s tests/agent-context -p 'test_aNN.py' -v и итоговый набор. Проверить типы Bun, cargo fmt, check, clippy, build, test, bun run check, M1c, M3 plugin, client, TUI и очистку. Все обязательные проверки и независимое ревью должны пройти.

### Акты E6-A7

Первичные результаты. Итоговые акты пересмотренных строк приведены [ниже](#дополнительные-акты-e6-a7).

- [A53 · M5.09.r.skill.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.skill.list.transform-order/attempt-04.json) · 4/14 · `a2a92992be69e2adcd47589717f593893c934543` · Полные записи zz-control и dc-skill по порядку, чтения без повторов, reload, восстановление списка и один финализатор.
- [A54 · M5.09.r.skill.list.error](../../../../../specs/evidence/rust-m5/6-011.skill.list.error/attempt-02.json) · 2/14 · `997c8337dd152f10996018f12b45cd39101ea4c9` · Original и Rust подтвердили очистку вкладов, снятие RPC, однократное завершение виновника и повторное обновление здорового навыка.
- [A55 · M5.10.r.skill.list.scope](../../../../../specs/evidence/rust-m5/6-012.skill.list.scope/attempt-01.json) · 1/14 · `43ad95c6ab9348c0deff65aa48e6adf944e97522` · Два чтения сохраняют порядок, снятие восстанавливает список, владелец активен до закрытия, один маркер.
- [A56 · M5.10.r.skill.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.skill.list.finalizer/attempt-01.json) · 1/14 · `15e8f891b823fe23bb66cacf635358f922cb174a` · Два чтения до сбоя, точная ошибка, снятие RPC, сохранение здорового вклада и однократная финализация подтверждены в Original и Rust.
- [A57 · M5.09.r.skill.reload.transform-order](../../../../../specs/evidence/rust-m5/6-011.skill.reload.transform-order/attempt-01.json) · 1/14 · `521e43d22744a9aeb57925a04e9bd494026f353c` · Повтор A,B затем A, затем без вызовов. Чтения не меняют журнал, снятие восстанавливает список.
- [A58 · M5.09.r.skill.reload.error](../../../../../specs/evidence/rust-m5/6-011.skill.reload.error/attempt-01.json) · 1/14 · `262dcdf9bafd39b14de2d4a4d0f58ed754b4bcd3` · После успешной перезагрузки исключение отключает только виновника. Следующая перезагрузка обновляет здоровый навык без дублей.
- [A59 · M5.10.r.skill.reload.scope](../../../../../specs/evidence/rust-m5/6-012.skill.reload.scope/attempt-01.json) · 1/14 · `fe06953fb745a4ccb90a6981d421a4e87be221c8` · Повтор A,B затем A, затем без вызовов. Владелец активен до закрытия, один маркер.
- [A60 · M5.10.r.skill.reload.finalizer](../../../../../specs/evidence/rust-m5/6-012.skill.reload.finalizer/attempt-01.json) · 1/14 · `ff3363d23531ce06d72ea97fe6442dc0c5b3420b` · Успешная перезагрузка сохраняет обе области. При ошибке завершён только виновник, после закрытия оба маркера однократны.
- [A61 · M5.09.r.skill.transform.transform-order](../../../../../specs/evidence/rust-m5/6-011.skill.transform.transform-order/attempt-01.json) · 1/14 · `3f90c89236676fc321bc61577b54358d1d55a6c1` · Двойное снятие B сохраняет A. После снятия A список исходный, владелец остаётся активным.
- [A62 · M5.09.r.skill.transform.error](../../../../../specs/evidence/rust-m5/6-011.skill.transform.error/attempt-02.json) · 2/14 · `baac157b083c8afc4b87a436da018d1de3e347d0` · Счётчик второй регистрации растёт при reload, два чтения его не меняют. После ошибки оба вклада удалены.
- [A63 · M5.10.r.skill.transform.scope](../../../../../specs/evidence/rust-m5/6-012.skill.transform.scope/attempt-01.json) · 1/14 · `bf629e6ed37e8b2b13a408c4b6edc8e1bb5a7bf0` · Временный навык исчез при выходе из области до reload. Постоянные навыки и RPC сохранены. Механизм State.transform общий с наблюдением областей A15.
- [A64 · M5.10.r.skill.transform.finalizer](../../../../../specs/evidence/rust-m5/6-012.skill.transform.finalizer/attempt-01.json) · 1/14 · `0d3b0fd05f3088850bc08e0f988e69069dc22899` · Ошибка и прерывание после подтверждения видимости сняли временные навыки, reload без их повторов. Маркеры однократны, постоянный RPC сохранился.

### Проверки кандидата

[Журнал проверок, первичный прогон в initial](../../../../../specs/evidence/rust-m5/e6-a7-checks.json) для первичной продуктовой ревизии `0d3b0fd05f3088850bc08e0f988e69069dc22899`. Общие проверки относятся ко всем строкам с неизменным продуктовым кодом. В Rust прошли fmt, check, clippy, build и 273 теста, 11 помечены ignored. В Bun прошли типы моста, типы фикстур и корневой check, 35 задач из кеша. В изоляции прошли M1c 21, M3 plugin 2, клиент 5, TUI 4. Итоговый набор agent-context 67 из 67 без пропусков. После прогонов в пространстве PID оставался только ps.

Матрицу чтения покрывают A53 и A55, повтор и снятие A57, A59, A61 и A63, сбой A54, A56, A58, A60, A62 и A64. [Наблюдение Promise](../../../../../specs/evidence/rust-m5/6-011.skill.list.error/original.md) показало возможную задержку снятия RPC после failed. [Наблюдение Effect](../../../../../specs/evidence/rust-m5/6-012.skill.list.finalizer/original.md) подтвердило однократное завершение владельца. Для временных областей общий механизм State.transform проверен по коду и наблюдению A15 для агентов. Для навыков проверены ошибка и прерывание через Rust CLI.

### Дополнительные акты E6-A7

- [A53 · M5.09.r.skill.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.skill.list.transform-order/attempt-06.json) · 6/14 · `8c74863df7f62b2dcc7cce94e4042ebf0f5d2c98` · Во всех состояниях контрольный ID встречается ровно один раз с точным значением.
- [A54 · M5.09.r.skill.list.error](../../../../../specs/evidence/rust-m5/6-011.skill.list.error/attempt-03.json) · 3/14 · `cb4a426a58dedfa036e1bed56d7f4cdfc1badf38` · Original и CLI с виновником первым подтвердили вставку, немедленный откат и сохранение статусов и RPC после повторного reload.
- [A55 · M5.10.r.skill.list.scope](../../../../../specs/evidence/rust-m5/6-012.skill.list.scope/attempt-02.json) · 2/14 · `422f3c7cf5a1ffd5af89f4f9f414a2c854e63fd0` · Уникальность контрольного ID и точный состав подтверждены во всех состояниях.
- [A56 · M5.10.r.skill.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.skill.list.finalizer/attempt-02.json) · 2/14 · `65b23fa546f5c68fb090560881296d63b115f8bb` · Original и Rust с виновником первым подтвердили вставку, немедленный откат и сохранение статусов и RPC.
- [A58 · M5.09.r.skill.reload.error](../../../../../specs/evidence/rust-m5/6-011.skill.reload.error/attempt-02.json) · 2/14 · `42641acfac97b7a89c57aef79476803b4e78e566` · Первый reload вызвал второй обработчик ровно один раз. Раннее чтение без вкладов виновника. A54 проверена повторно.
- [A60 · M5.10.r.skill.reload.finalizer](../../../../../specs/evidence/rust-m5/6-012.skill.reload.finalizer/attempt-02.json) · 2/14 · `95a46f6aaeedda22f85fff19017a1439b8839af3` · Первый reload вызвал второй обработчик ровно один раз. Вклады виновника отсутствовали при первом чтении после сбоя. A56 проверена повторно.
- [A61 · M5.09.r.skill.transform.transform-order](../../../../../specs/evidence/rust-m5/6-011.skill.transform.transform-order/attempt-02.json) · 2/14 · `5073440cc082ee62c90cd41a2aa845f803afa8d7` · Второе снятие B не меняет ни журнал, ни список. Следующий reload вызывает только A.
- [A62 · M5.09.r.skill.transform.error](../../../../../specs/evidence/rust-m5/6-011.skill.transform.error/attempt-03.json) · 3/14 · `1ab746c24afc2d01e98964c4f46ad174b57a4bb9` · editor.get подтвердил вставку до исключения. Первое чтение после reload уже без обоих вкладов.
- [A63 · M5.10.r.skill.transform.scope](../../../../../specs/evidence/rust-m5/6-012.skill.transform.scope/attempt-02.json) · 2/14 · `5b991972b124ce892c5e4322da84f446806b1650` · Второе снятие B не меняет ни журнал, ни список. Временный навык удаляется при закрытии области.
- [A64 · M5.10.r.skill.transform.finalizer](../../../../../specs/evidence/rust-m5/6-012.skill.transform.finalizer/attempt-02.json) · 2/14 · `0d31738342def00a1904a02e3fad53814dc753bb` · При видимом навыке нет маркера. После ошибки и прерывания reload вызывает постоянный обработчик один раз и не вызывает временные.
## Auto Run Result

Приняты 12 строк E6-A7 на Linux ARM64. В 22 продуктовых коммитах добавлены тесты и плагины в rust/e2e/tests/agent-context. В test_a53.py–test_a64.py проверены публичные вызовы CLI, в a53*.ts–a64*.ts реализованы сценарии плагинов, два original-*.test.ts проверяют очистку владельца в эталонном окружении. Изменения кода моста не потребовались. В управляющей ветке обновлены журнал эпика, родительская спецификация, статусы и счётчик. В specs/evidence/rust-m5 сохранены акты и общий журнал проверок, в specs — парные задания.

После независимых построчных ревью выполнены четыре проверки BMAD. Из 13 замечаний после объединения двух указаний на один пропуск исправлены 8 средних и 2 низких. Отклонены два замечания с обоснованиями в журнале, отложенных нет. Повторные ревью уточнений без нерешённых дефектов. Дополнительный проход не рекомендован, конкретных непроверенных рисков в исправленных сценариях не выявлено.

Окончательная продуктовая ревизия `0d31738342def00a1904a02e3fad53814dc753bb`. После исправлений повторно прошли все 67 тестов agent-context, M1c 21, M3 plugin 2, клиент 5, TUI 4, проверки Cargo, типы моста, проверка типов изменённых фикстур и bun run check. При изменённом порядке плагинов оба точечных запуска Original прошли по 28 проверок. Использовано 28 попыток по 12 независимым бюджетам. Активных попыток нет. Следующий раздел E6-A8.

Проверки ограничены указанными окружениями и плагинами V2. Прямого отказа у list нет. Отключение проверено через сбой преобразования и последующее чтение. Результат не характеризует выполнение содержимого навыков, другие платформы и произвольные плагины.
