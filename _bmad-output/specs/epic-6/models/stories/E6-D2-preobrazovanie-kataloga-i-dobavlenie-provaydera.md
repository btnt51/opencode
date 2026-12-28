---
title: Преобразование каталога и добавление провайдера
type: chore
created: '2026-12-28'
status: done
baseline_revision: 97717ceeea15658fc946d6d9fd730a95a267f530
product_baseline: d1809dccd0c8516344e4b5a8995b5ef09bcab637
review_loop_iteration: 0
followup_review_recommended: false
context: [specs/rust-m5-model-context-d20-implementation-v1.0.md]
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

Отдельно подтвердить паритет provider.transform и editor.provider.add через настоящие плагины V2 и исправить обнаруженные расхождения.

## Boundaries & Constraints

Только E6-D2, по одной активной строке на Linux ARM64, с изоляцией M4, раздельными актами и бюджетами. Без облака и изменения клиентов.

## I/O & Edge-Case Matrix

|Сценарий|Вход|Результат|Ошибка|
|---|---|---|---|
|Повтор|A,B,C со снятием B, затем C|ABC, AC, A, восстановление исходного списка|Нет|
|Добавление|Замена X из пары X,Y|Позиция сохранена, модели и подключение заменены|Нет|
|Сбой|Исключение после вставки|Откат обоих вкладов, здоровый RPC работает|failed, затем CALL_FAILED|
|Временная область|Выход, ошибка или прерывание|Восстановление A, однократное закрытие|Исходная ошибка области сохранена|

</intent-contract>

## Code Map

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts и main.ts передают плагину контекст SDK, проверять ctx.provider.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — core/src/provider.ts:345–357,399–411,473–485,516–523, plugin/host.ts:202–226, state.ts:63–76,191–270, plugin.ts:65–77,200–237, rpc.ts:72–90. plugin/src/{promise,effect}/provider.ts, promise/adapter.ts, effect/registration.ts, schema/src/{provider,model,connection,location}.ts.
- Н в specs/evidence/ — rust-m0r2-plugin-success/server-registry-v232/runtime50/result.json, editor-catalog-v232/runtime65/result.json, domain-v232/runtime36/result.json. Общий механизм областей по rust-m5/6-012.agent.transform.scope/original-02/result.json. Откат двух регистраций и RPC по 6-011.skill.list.error/original-03.log и 6-012.skill.list.finalizer/original-02.log. Не выдавать их за прямые наблюдения сбоя provider.

## Tasks & Acceptance

Даны плагины указанного режима, когда тестировщик выполняет операцию через CLI в rust/e2e/tests/model-context/test_dNN.py с dNN*.ts или общей фикстурой, тогда требуются следующие результаты. Реализатор работает только над зарезервированной строкой из context. При расхождении проверяет rust/bridge-host/sdk.ts и main.ts. Координатор ведёт отдельные акты specs/evidence/rust-m5 и счётчик specs/rust-task-attempts.json.

- [x] D13 `M5.09.r.provider.transform.transform-order` · Журнал A,B,C и значения ABC, AC и A после снятий.
- [x] D14 `M5.09.r.provider.transform.error` · Две регистрации виновника, откат при повторе и изоляция.
- [x] D15 `M5.10.r.provider.transform.scope` · Временное изменение AB и восстановление A.
- [x] D16 `M5.10.r.provider.transform.finalizer` · Ошибка области и прерывание после подтверждения AB.
- [x] D17 `M5.09.r.editor.provider.add.transform-order` · Добавление X,Y и замена X с моделями и подключением.
- [x] D18 `M5.09.r.editor.provider.add.error` · Сбой после подтверждённого add с моделями.
- [x] D19 `M5.10.r.editor.provider.add.scope` · Временный add и автоматическое восстановление.
- [x] D20 `M5.10.r.editor.provider.add.finalizer` · Ошибка и прерывание после временного add.

## Spec Change Log

## Review Triage Log

### 2026-12-28 — Review pass

- verdicts: 12 findings — high 0, medium 9, low 2, false 1, maybe-false 0
- findings:
  - [medium] [patch] Отсчёт после возврата RPC позволял превысить пять секунд. D14 и D18 включают вызов в общий срок.
  - [medium] [patch] Одиночный вызов первого преобразования после сбоя не оставлял следа. Оба входа записываются с момента arm и сверяются до EOF.
  - [medium] [patch] Сортировка моделей совпадала с порядком вставки. D17, D19 и D20 используют обратный порядок и дубликат.
  - [medium] [patch] Слияние могло сохранить необязательное поле. Только у исходной записи есть body.
  - [medium] [patch] Сравнение подключения с самим собой пропускало мутацию. Ожидаемые env и credential отделены от входных объектов.
  - [medium] [patch] Поверхностный снимок разделял изменяемые записи. Добавлены независимые снимки полных записей с моделями и подключениями.
  - [medium] [patch] Совпадение сообщений скрывало подмену ошибки. D16 и D20 проверяют идентичность Error.
  - [false] [reject] Гонка двух setup при открытии в заданном порядке не воспроизводится по коду. В закреплённом packages/core/src/plugin.ts:157–166 следующая активация начинается после завершения load предыдущей. Снимок уже записан.
  - [low] [patch] В сведениях о двух неудачах D13 недоставало связи с командами и версиями. В журнале проверок указаны параметры и сохранённый вывод. Исходные байты промежуточных тестов и их хеши недоступны.
  - [low] [patch] В журнал добавлены оболочка изоляции, пути и переменные запуска на использованной машине.
  - [medium] [patch] Независимая проверка credential из слоя проверки покрытия совпала с замечанием о входных ссылках. Проверяются в том числе id, label и method.
  - [medium] [patch] Восстановление одних метаданных скрывало старые модели или подключение. Наблюдатель C проверяет обе версии через редактор, включая повтор после снятия B.

Проверка соответствия намерению подтвердила границы публичного API и раздельную приёмку. Самостоятельного канала ошибок у add нет, D18 проверяет исключение после успешной вставки.

## Design Notes

Публичный V2 ctx.provider.transform(syncCallback). Снимок исходного list до регистраций. Проверять исходные ответы get/list до RPC, точное расположение с directory у Promise, полный ctx.location у Effect до RPC, полные Info и сохранность остальных записей. Два чтения не меняют счётчики. Каждый reload возвращает undefined. Маркеры без ранней очистки, один после закрытия соответствующего владельца. Число вызовов настройки свободно. A добавляет X, B дописывает к имени A букву B через editor.update, D13 дополнительно C. Проверить промежуточные значения, журнал, get/list. После снятия B у D13 имя AC, после C — A. editor.add({info,models,sourceConnection?}) возвращает undefined. A добавляет X,Y в обратном алфавитном порядке. B заменяет X на прежней позиции с полной заменой моделей и подключения. Проверить ранний снимок, свежие массивы list с теми же объектами, совпадение с get, глубокую копию info. В record.models дубликат ID сохраняет последнее значение на первой позиции, чужой providerID заменяется ID владельца без мутации входа. Пример Model.Info.default(providerID,Model.ID.make("test")). Покрыть отсутствие подключения, {type:"env",name:"TEST_UNUSED"} и {type:"credential",id:"cred_test",label:"test",method:"key"} без интеграции. Привязанные записи видны get, исключены из доступного list. Явный reload повторяет активные callback по одному в порядке регистрации. Первый await registration.dispose() немедленно повторяет оставшиеся по одному, повторное снятие ничего не добавляет. Проверить после каждого шага и восстановить baseline.

Открыть [виновник,здоровый]. Две регистрации виновника. Оба active, RPC доступны, успешный replay +1. Второй callback виновника по сигналу добавляет частичную запись, подтверждает через editor.get/list и бросает исключение. Для D18 подтвердить add и модели до исключения. Здоровый вызывает reload, сразу list и get прежнего и частичного ID, оба отсутствуют с Provider not found: <id>. За общий срок 5 секунд дождаться failed с Plugin disabled after provider.transform failed. Check server logs for details., ref ^err_[0-9a-f]{8}$, CALL_FAILED и одного маркера. Промежуточный ping допустим. Здоровый active, счётчик N+1…N+2, после очистки N+2. Следующий reload N+3, проверить новый здоровый вклад, оба статуса, недоступность первого RPC, отсутствие обоих ID и повторной очистки. B внутри Effect.scoped, без ручного снятия. При выходе один проход A, сразу один маркер области до следующего RPC, два чтения стабильны, следующий reload только A один раз. Перепроверить маркеры после закрытия.
## Verification

Из rust/e2e выполнить PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d*.py' -v и отдельные запуски по ID, убедиться в обнаружении каждого теста. Проверить типы Bun, cargo fmt, check, clippy, build, test, bun run check, M1c, M3 plugin, client, TUI и очистку. Все обязательные проверки и независимое ревью должны пройти.

### Акты E6-D2

Первичные результаты. Итоговые акты пересмотренных строк приведены [ниже](#дополнительные-акты-e6-d2).

- [D13 · M5.09.r.provider.transform.transform-order](../../../../../specs/evidence/rust-m5/6-011.provider.transform.transform-order/attempt-03.json) · 3/14 · `5019d25622f58922b11ac2ee87652c7a8a8ff7bc` · Имена ABC, AC, A и исходный каталог после снятия. Журнал и обе формы чтения проверены.
- [D14 · M5.09.r.provider.transform.error](../../../../../specs/evidence/rust-m5/6-011.provider.transform.error/attempt-01.json) · 1/14 · `46d09532009f4c09b2efc99d15a7eedd6c9d31e1` · Обе регистрации сняты. Проверены ref, точное сообщение, старый и частичный ID, RPC, повтор здорового вклада и однократное закрытие.
- [D15 · M5.10.r.provider.transform.scope](../../../../../specs/evidence/rust-m5/6-012.provider.transform.scope/attempt-01.json) · 1/14 · `79e9152177959b328141b1a55c53b6dc741fd640` · Внутри области AB, после выхода A и один маркер. Два чтения не меняют журнал, reload вызывает только A.
- [D16 · M5.10.r.provider.transform.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.transform.finalizer/attempt-01.json) · 1/14 · `609f9a1512c86df34aeb8ecef40cfbc043f7bdb7` · Два процесса подтвердили восстановление A после ошибки и прерывания. Видимость AB и причина завершения проверены.
- [D17 · M5.09.r.editor.provider.add.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.provider.add.transform-order/attempt-01.json) · 1/14 · `6bceee4240d2bf10bdf26fda86df68f620ab380c` · Замена X сохранила позицию, полностью заменила модели и подключение. Проверены копия headers, нормализация модели и фильтрация list.
- [D18 · M5.09.r.editor.provider.add.error](../../../../../specs/evidence/rust-m5/6-011.editor.provider.add.error/attempt-01.json) · 1/14 · `1c67b33bf3f76b3f4d5afc59f15e36c896b849f1` · До исключения подтверждены провайдер и две модели. Вклады виновника исключены немедленно, здоровый RPC сохранился.
- [D19 · M5.10.r.editor.provider.add.scope](../../../../../specs/evidence/rust-m5/6-012.editor.provider.add.scope/attempt-01.json) · 1/14 · `48c10e76daae1798720e62cab6882a4d1c8dcfd1` · В области заменены модели и подключение, после выхода восстановлен X. Журнал и маркеры соответствуют ожидаемым.
- [D20 · M5.10.r.editor.provider.add.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.add.finalizer/attempt-01.json) · 1/14 · `8c7ef2a968d179f4e38b97b9d02546c545ebef45` · Два процесса подтвердили восстановление записи после ошибки и прерывания, один повтор A и маркеры.

### Проверки кандидата

[Журнал проверок](../../../../../specs/evidence/rust-m5/e6-d2-checks.json) и [архив вывода](../../../../../specs/evidence/rust-m5/e6-d2-logs.tar.gz) для первичной продуктовой ревизии `8c7ef2a968d179f4e38b97b9d02546c545ebef45`. На неизменном коде моста прошли fmt, check, clippy, build, 273 теста Rust, 11 ignored. Типы моста, фикстур и bun run check прошли, 35 задач из кеша. В изоляции прошли M1c 21, M3 plugin 2, клиент 5, TUI 4 и 23 теста model-context без пропусков. D16 и D20 содержат по два отдельных процесса. Фикстуры проверены с настройками пакетов plugin и ai, включая noUncheckedIndexedAccess=false.

Порядок и снятие проверены через D13 и D17, откат и очистка владельца через D14 и D18, нормальные и аварийные выходы через D15–16 и D19–20. Прямые измерения выполнены на Rust. Значения и порядок эталона по коду, наблюдения общего механизма приведены в Code Map. В D13 уточнено различие публичного location у Promise и полного location у Effect до передачи через RPC. В архиве сохранены types13-1 и d13-2 с первыми сбоями. Промежуточные незакоммиченные версии фикстур не сохранены.

### Дополнительные акты E6-D2

- [D14 · M5.09.r.provider.transform.error](../../../../../specs/evidence/rust-m5/6-011.provider.transform.error/attempt-02.json) · 2/14 · `6f551a3d3a2e3267f86f5062b439ce23003c2850` · Общий срок от вызова сбоя соблюдён. В журнале только первый и второй входы до EOF.
- [D16 · M5.10.r.provider.transform.finalizer](../../../../../specs/evidence/rust-m5/6-012.provider.transform.finalizer/attempt-02.json) · 2/14 · `8072b36831da23e83d6f9bc9d72de12621175fe7` · После выхода перехвачен исходный объект Error и проверен точный текст. Оба сценария прошли.
- [D17 · M5.09.r.editor.provider.add.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.provider.add.transform-order/attempt-02.json) · 2/14 · `1a91fead5e31273c6e38a5a74b29eb2fc1c1a332` · Наблюдатель подтвердил полные модели и подключение до и после снятия B. Проверены снимки, замена body, порядок zz и aa.
- [D18 · M5.09.r.editor.provider.add.error](../../../../../specs/evidence/rust-m5/6-011.editor.provider.add.error/attempt-02.json) · 2/14 · `ead8a88625ceb25210b9d0a8b54a4cb12342f674` · Сбой после add, отключение и очистка уложились в пять секунд. Журнал обоих входов не изменился после восстановления и EOF.
- [D19 · M5.10.r.editor.provider.add.scope](../../../../../specs/evidence/rust-m5/6-012.editor.provider.add.scope/attempt-04.json) · 4/14 · `322ca461afbaa6020f6b0e391adffe0e776f31d5` · Наблюдатель подтвердил возврат моделей и подключения A после автоматического снятия B. При снятии C и A восстановлен весь каталог.
- [D20 · M5.10.r.editor.provider.add.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.add.finalizer/attempt-02.json) · 2/14 · `de333bc55fb853dd2af89f129d7f1786253d3ec4` · Два процесса подтвердили восстановление моделей и подключения A после ошибки и прерывания. Проверены объект ошибки, снятие C и A и исходный каталог. Полный повтор прошёл.
## Auto Run Result

Приняты 8 строк E6-D2 на Linux ARM64. В 14 продуктовых коммитах добавлены тесты и плагины в rust/e2e/tests/model-context. В test_d13.py–test_d20.py проверены публичные вызовы CLI, в d13*.ts–d20*.ts реализованы сценарии плагинов. Изменения кода моста не потребовались. В управляющей ветке обновлены журнал эпика, родительская спецификация, статусы и счётчик. В specs/evidence/rust-m5 сохранены акты и общий журнал проверок, в specs — парные задания.

После независимых построчных ревью выполнены четыре проверки BMAD. После группировки повторов исправлены 8 средних и 2 низких замечания с ограничением по промежуточным версиям тестов. Одно замечание отклонено по причине, указанной в журнале. Отложенных нет. Уточнения прошли независимые повторные ревью. Дополнительный проход не рекомендован, конкретных непроверенных рисков в исправленных сценариях не выявлено.

Окончательная продуктовая ревизия `de333bc55fb853dd2af89f129d7f1786253d3ec4`. После исправлений повторно прошли все 23 теста model-context, M1c 21, M3 plugin 2, клиент 5, TUI 4, проверки Cargo, типы моста, типы изменённых фикстур и bun run check. Первичный прогон сохранён в initial общего журнала. Использовано 18 попыток по 8 независимым бюджетам. Активных попыток нет. Следующий раздел E6-D3.

Наблюдения относятся к указанным версиям и тестовым плагинам V2. Прямой замер Original для сбоя provider не выполнялся. Для неудачных попыток сохранены вывод, команды и базовые ревизии. Для D19 сохранён промежуточный diff, для D13 промежуточные варианты тестов отдельно не сохранены.
