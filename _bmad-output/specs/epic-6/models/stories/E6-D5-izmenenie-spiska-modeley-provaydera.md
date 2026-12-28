---
title: 'Изменение списка моделей провайдера'
type: chore
created: '2026-12-28'
status: done
baseline_revision: a2c80a9666322bd4f35814812395ce702b3f6240
product_baseline: b88c8b4fdd9d757bdb66d3d507481d3c2ed2c48c
review_loop_iteration: 0
followup_review_recommended: true
context: ['specs/rust-m5-model-context-d37-implementation-v1.3.md']
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

**Проблема.** Для трёх операций над моделями редактора провайдеров не проверено соответствие Rust закреплённому Original через CLI.

**Подход.** Для каждого метода раздельно проверить Promise и Effect на неизменённых плагинах.

## Boundaries & Constraints

Только E6-D5, Linux ARM64, одна активная строка, изоляция M4. Без облака и реальных секретов. Не менять Original и клиент.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| set | b1,c,b2 | b2,c с ID владельца | пустой список очищает |
| update | изменение z | сохраняются ID и порядок | отсутствующая модель создаётся |
| remove | z,a | остаётся a | повтор и неизвестный провайдер безопасны |

</intent-contract>

## Code Map

По AGENTS.md implementer проверяет только активную строку счётчика по соответствующему заданию specs/rust-m5-model-context-dNN-implementation-v1.*.md с наибольшим номером версии. Тесты пишет независимый tester, проверки и учёт выполняет координатор.

- epic-six в rust/target/seq-refactor-worktree. rust/bridge-host/{main,sdk}.ts передают контекст SDK. Менять только при расхождении. В rust/e2e/tests/model-context переиспользовать D29–D32 и драйвер из tests/agent-context.
- Контракт по 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/provider.ts:345–357,382–455, aisdk-native.ts:82–134, packages/schema/src/model.ts Info.default. Наблюдения общей очистки в specs/evidence/rust-m0r2-plugin-success/{editor-catalog-v232/runtime65,domain-v232/runtime36}/result.json. Конкретные операции сверять по manifest.json.gz историй 6-011 и 6-012 в specs/evidence/rust-m5.

## Tasks & Acceptance

Даны активный X и скрытый Y с подключением. Когда редактор выполняет операцию в CLI bridge, тогда модели соответствуют таблице, исходный каталог и провайдеры сохранены. Для каждой строки в rust/e2e/tests/model-context добавить следующие проверки.

- [x] D37 `M5.09.r.editor.provider.models.set.transform-order` · `test_d37.py`, `d37*.ts` · reload даёт ABC, после снятия B остаётся AC, повторная очистка безопасна.
- [x] D38 `M5.09.r.editor.provider.models.set.error` · `test_d38.py`, `d38*.ts` · ошибка отключает виновника, здоровый владелец видит восстановленный каталог.
- [x] D39 `M5.10.r.editor.provider.models.set.scope` · `test_d39.py`, `d39*.ts` · закрытие области снимает B и вызывает маркер единожды.
- [x] D40 `M5.10.r.editor.provider.models.set.finalizer` · `test_d40.py`, `d40*.ts` · ошибка и прерывание снимают B с одним маркером и сохранением причины.
- [x] D41 `M5.09.r.editor.provider.models.update.transform-order` · `test_d41.py`, `d41*.ts` · reload даёт ABC, после снятия B остаётся AC, повторная очистка безопасна.
- [x] D42 `M5.09.r.editor.provider.models.update.error` · `test_d42.py`, `d42*.ts` · ошибка отключает виновника, здоровый владелец видит восстановленный каталог.
- [x] D43 `M5.10.r.editor.provider.models.update.scope` · `test_d43.py`, `d43*.ts` · закрытие области снимает B и вызывает маркер единожды.
- [x] D44 `M5.10.r.editor.provider.models.update.finalizer` · `test_d44.py`, `d44*.ts` · ошибка и прерывание снимают B с одним маркером и сохранением причины.
- [x] D45 `M5.09.r.editor.provider.models.remove.transform-order` · `test_d45.py`, `d45*.ts` · reload даёт ABC, после снятия B остаётся AC, повторная очистка безопасна.
- [x] D46 `M5.09.r.editor.provider.models.remove.error` · `test_d46.py`, `d46*.ts` · ошибка отключает виновника, здоровый владелец видит восстановленный каталог.
- [x] D47 `M5.10.r.editor.provider.models.remove.scope` · `test_d47.py`, `d47*.ts` · закрытие области снимает B и вызывает маркер единожды.
- [x] D48 `M5.10.r.editor.provider.models.remove.finalizer` · `test_d48.py`, `d48*.ts` · ошибка и прерывание снимают B с одним маркером и сохранением причины.

## Spec Change Log

- D38, D42, D46. В сбойном обработчике Y виден только редактору. До сбоя и после восстановления публичный get(Y) должен сообщать об отсутствии провайдера. Уточнение внесено в обе версии заданий для исполнителя и тестировщика.
- D41–D44. Аргумент callback сравнивается по полному значению с независимой копией. Для новых Y и Z проверяется точный состав модели без дополнительных полей.

- По итогам ревью добавлены обратный порядок замены, одинаковые ключи разных провайдеров и точная проверка причин завершения. Сценарий D40 с полным сравнением Cause вернул CALL_FAILED. В v1.4 сравниваются все причины без переменных аннотаций трассировки.

## Review Triage Log

### 2026-12-28 — Review pass

- verdicts: 14 findings — high 0, medium 4, low 5, false 5, maybe-false 0
- findings:
  - [medium] [patch] Отсутствующий провайдер проверялся после удаления z. D45–D48 теперь сначала проверяют неизменность каталога при remove(Z,z).
  - [medium] [patch] У X и Y не совпадали ключи. D45–D48 проверяют сохранение z и подключения Y при удалении z у X.
  - [medium] [patch] Алфавитный порядок совпадал с ожидаемым. D37–D40 сначала проверяют c,b и затем b,c.
  - [false] [reject] Изменение Model.Info.default в зависимости не исказило результат. Для этой ревизии сверены обе функции default со схемой Original. В отчёте сохранены независимые значения и идентификаторы исходников.
  - [false] [reject] Исходный префикс требуется сравнивать на выходе обработчиков, что делает checkOriginal. Состояние X/Y и ссылки проверяются после действий. Восстановление посторонней записи внутри обработчика не наблюдалось.
  - [false] [reject] checkedAt подтверждает отсутствие X/Y. Ошибка последующих проверок отключила бы здоровый плагин и нарушила обязательные проверки RPC, статуса и маркера.
  - [false] [reject] ping возвращает копию счётчиков и не содержит ветви с исключением. Вместе с CALL_FAILED проверяются статус failed и однократная очистка. Внутреннее устройство реестра не является публичным результатом.
  - [false] [reject] Успех ps сам по себе недостаточен. Координатор проверяет таблицу процессов при разборе журналов перед приёмкой и при упаковке. Дополнительно сохранён код проверки.
  - [low] [patch] Для Cargo, клиента и TUI окружение наследовалось. Выполнена дополнительная проверка с env -i, HOME и PATH. В архиве сохранены оба набора результатов.
  - [low] [reject] Пропущен PYTHONPATH в сокращённой команде истории. Исполняемые команды в заданиях и актах содержат его. Уточнено в итоговой инструкции запуска.
  - [low] [reject] В карте указана начальная версия задания. В итоговой сводке перечислены действующие версии. Первичные задания сохранены для истории.
  - [low] [patch] Добавлены ссылки и контрольные суммы журналов неудачных попыток. Первая несохранённая версия d41.ts недоступна, ошибка типов зафиксирована в types41-1.
  - [low] [reject] На момент проверки история находилась в in-review. Отправка веток и сверка Git выполняются после закрытия истории по отдельному указанию пользователя.
  - [medium] [patch] Effect.flip мог скрыть дополнительную причину сбоя. D40, D44 и D48 проверяют Exit, единственную причину Fail и идентичность ошибки. Метаданные трассировки в сравнение не входят.

Проверка полноты не выявила иных пробелов. Аудит границ подтвердил, что указатель следующей задачи обновлён без запуска следующего мини-эпика.

## Verification

Эталонные значения установлены по закреплённому коду. Условия завершения и очистки основаны на ранее принятых общих наблюдениях M0.53. Новые наблюдения получены через CLI Rust на Linux ARM64. Original повторно не запускали. Изменений реализации моста не потребовалось.

[Результаты проверок](../../../../../specs/evidence/rust-m5/e6-d5-checks.json) · [Архив журналов](../../../../../specs/evidence/rust-m5/e6-d5-logs.tar.gz) · [Первая попытка D41](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.update.transform-order/attempt-01.json)

Для каждой строки проверить типы Bun, выполнить PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_dNN.py' -v из rust/e2e и независимое ревью. Общие проверки неизменённого продукта включают cargo fmt, check, clippy, build, test, типы моста, M1c, плагины, клиент, TUI и bun run check. Все должны завершиться успешно. Сохранить отдельные акты и сверить журнал.

### Акты E6-D5

- [D37 · M5.09.r.editor.provider.models.set.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.set.transform-order/attempt-01.json) · 1/14 · `efc8112c46be1740b178aee8c0c5b9084d17af67` · Замена, повторные ID, общий массив, очистка и создание провайдера, порядок ABC, AC, A и снятие регистраций.
- [D38 · M5.09.r.editor.provider.models.set.error](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.set.error/attempt-01.json) · 1/14 · `97630a2330db55304eb7de2d148c71a927f33bd0` · Замена, повторные ID, общий массив, очистка и создание провайдера, отключение виновника, восстановление каталога и очистка.
- [D39 · M5.10.r.editor.provider.models.set.scope](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.set.scope/attempt-01.json) · 1/14 · `52f88ad8a1e07f340bc9ec63b413503f184daa06` · Замена, повторные ID, общий массив, очистка и создание провайдера, снятие регистрации при успешном закрытии области.
- [D40 · M5.10.r.editor.provider.models.set.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.set.finalizer/attempt-01.json) · 1/14 · `1522abc78d1342398a17f9464ae4ce0c3afd49e7` · Замена, повторные ID, общий массив, очистка и создание провайдера, однократная финализация при ошибке и прерывании.
- [D41 · M5.09.r.editor.provider.models.update.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.update.transform-order/attempt-02.json) · 2/14 · `d13d2a034890325d6a96f756df250ba9e2998731` · Изменение, сохранение ID, нормализация пакета и создание модели, порядок ABC, AC, A и снятие регистраций.
- [D42 · M5.09.r.editor.provider.models.update.error](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.update.error/attempt-01.json) · 1/14 · `ebf64d515470611175ba80d11436f7936aeb0b21` · Изменение, сохранение ID, нормализация пакета и создание модели, отключение виновника, восстановление каталога и очистка.
- [D43 · M5.10.r.editor.provider.models.update.scope](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.update.scope/attempt-01.json) · 1/14 · `9c979014d0a5dbfa4be3bbd3b3f7dba9689c69e8` · Изменение, сохранение ID, нормализация пакета и создание модели, снятие регистрации при успешном закрытии области.
- [D44 · M5.10.r.editor.provider.models.update.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.update.finalizer/attempt-01.json) · 1/14 · `4f6f40ad9bd246bccbaf458fb2512348b6df634d` · Изменение, сохранение ID, нормализация пакета и создание модели, однократная финализация при ошибке и прерывании.
- [D45 · M5.09.r.editor.provider.models.remove.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.remove.transform-order/attempt-01.json) · 1/14 · `d8297ee4a82a37cb95d8c698d2d406dc0f770c9f` · Удаление, повтор, неизвестные ID и пустой список, порядок ABC, AC, A и снятие регистраций.
- [D46 · M5.09.r.editor.provider.models.remove.error](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.remove.error/attempt-01.json) · 1/14 · `5786d922aedfcc2b94051401ad37743a8a22a5e0` · Удаление, повтор, неизвестные ID и пустой список, отключение виновника, восстановление каталога и очистка.
- [D47 · M5.10.r.editor.provider.models.remove.scope](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.remove.scope/attempt-01.json) · 1/14 · `a1012b1d7a372a3de25da577709b7023733e142a` · Удаление, повтор, неизвестные ID и пустой список, снятие регистрации при успешном закрытии области.
- [D48 · M5.10.r.editor.provider.models.remove.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.remove.finalizer/attempt-01.json) · 1/14 · `dae877a5c74ae9979e29ab5f7fc2d803beab6687` · Удаление, повтор, неизвестные ID и пустой список, однократная финализация при ошибке и прерывании.

### Дополнительные акты E6-D5

- [D37 · M5.09.r.editor.provider.models.set.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.set.transform-order/attempt-02.json) · 2/14 · `5ee311c4f45dc4dce86c002b4dc10ddabb14c684` · Проверен порядок c,b перед заменой с дубликатом.
- [D38 · M5.09.r.editor.provider.models.set.error](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.set.error/attempt-02.json) · 2/14 · `72044221ed2aae894206cd781bbfda9cdf8a07b0` · Проверен порядок c,b перед заменой с дубликатом.
- [D39 · M5.10.r.editor.provider.models.set.scope](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.set.scope/attempt-02.json) · 2/14 · `64df98cfeaaebf2b67520c285197b52b95e2de21` · Проверен порядок c,b перед заменой с дубликатом.
- [D40 · M5.10.r.editor.provider.models.set.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.set.finalizer/attempt-03.json) · 3/14 · `37647c9714da9cdd41f00a0d2734c8945a52759d` · Проверен порядок c,b перед заменой с дубликатом. Проверена полная причина ошибки Effect.
- [D44 · M5.10.r.editor.provider.models.update.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.update.finalizer/attempt-02.json) · 2/14 · `877f40dec492aae338df975eb3667466e687c518` · Проверена полная причина ошибки Effect.
- [D45 · M5.09.r.editor.provider.models.remove.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.remove.transform-order/attempt-02.json) · 2/14 · `8be504837af8f19ab45a299d3d0385e21d427f1e` · Проверены совпадающие ключи у разных провайдеров и отсутствующий Z.
- [D46 · M5.09.r.editor.provider.models.remove.error](../../../../../specs/evidence/rust-m5/6-011.editor.provider.models.remove.error/attempt-02.json) · 2/14 · `5d598f50ccb0c65d26c9234c8a5d25204a3adf2f` · Проверены совпадающие ключи у разных провайдеров и отсутствующий Z.
- [D47 · M5.10.r.editor.provider.models.remove.scope](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.remove.scope/attempt-02.json) · 2/14 · `ad46989ef19be82420e14b127c4f4bbd7961ce40` · Проверены совпадающие ключи у разных провайдеров и отсутствующий Z.
- [D48 · M5.10.r.editor.provider.models.remove.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.provider.models.remove.finalizer/attempt-02.json) · 2/14 · `2854f24c9d1a54ce1ea6f6a6bc57eed7d78cc06f` · Проверены совпадающие ключи у разных провайдеров и отсутствующий Z. Проверена полная причина ошибки Effect.

## Auto Run Result

Приняты все 12 строк E6-D5, по шесть в 6-011 и 6-012. В epic-six создан 21 коммит, итоговая ревизия `2854f24c9d1a54ce1ea6f6a6bc57eed7d78cc06f`. В rust/e2e/tests/model-context добавлены 15 плагинов d37–d48 на TypeScript и 12 модулей test_d37.py–test_d48.py с 15 сценариями CLI. Рабочий код моста и клиент не менялись.

В rust-foundation обновлены epic-6-execution.json и spec-epic-6.md, родительские статусы rust-migration-tasks.md и счётчик rust-task-attempts.json. В specs хранятся парные задания, в specs/evidence/rust-m5 отдельные акты, итоговый отчёт и архив. Актуальные версии заданий D37–39 и D45–47 — v1.3, D40, D44 и D48 — v1.4, D41 и D43 — v1.1, D42 — v1.2.

Все 58 тестов model-context прошли дважды, включая прогон после доработок. Проверки типов плагинов и моста, cargo fmt, check, clippy, build, test успешны. В Cargo прошли 273 теста, 11 помечены ignored. M1c 21, плагины 2, клиент 5, TUI 4 прошли. Cargo, клиент и TUI повторены с очищенным окружением. bun run check завершил 35 из 35 задач из кэша. В изолированных запусках после завершения остался только ps.

Разбор 14 замечаний приведён выше с причинами каждого решения. Исправлено 4 группы medium и 2 low, high 0. Отложенных замечаний нет. Повторные построчные ревью пройдены. Рекомендуется дополнительное ревью при смене зависимостей, поскольку эталонные значения Model.Info.default в тестах читаются из SDK и могут измениться вместе с ним. Здесь соответствие закреплённому Original проверено отдельно. Неудачные редакции тестов D41 и D40 до коммита не сохранены, в архиве есть их журналы.

Всего 23 попытки, включая две неудачные. Остаток у D40 — 11, у D42 и D43 — по 13, у остальных — по 12. Активных попыток нет. Следующий мини-эпик не запускался.
