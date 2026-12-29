---
title: 'Провайдеры модели в редакторе'
type: chore
created: '2026-12-29'
status: done
baseline_revision: ecb80756899765c3543c8d395de307971b5b8e96
review_loop_iteration: 0
followup_review_recommended: true
product_baseline: 86e70c44e14a32bd5527e24dc2797501124ad939
context: ['specs/rust-m5-model-context-d73-implementation-v1.0.md']
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

До этого запуска совместимость методов раздела E6-D8 с Original не подтверждена отдельно. Проверить синхронные операции редактора в неизменённых Promise и Effect плагинах через публичный Rust CLI.

## Boundaries & Constraints

Только строки E6-D8 по порядку, одна активная попытка, максимум 14 на ID. Linux ARM64, изоляция M4, без внешней сети и реальных секретов. Сохранить неизменённые плагины и клиент. Не менять Original.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| provider.get | ID активного или недоступного провайдера | исходная запись, включая карту и подключение | неизвестный ID даёт undefined |
| provider.list | провайдеры X,W,Y | все записи в порядке вставки | изменение и удаление моделей сохраняет исходные записи |

</intent-contract>

## Code Map

- В epic-six проверять rust/bridge-host/sdk.ts:306–340, packages/core/src/model.ts:85–157 и plugin/host.ts. Исправлять только доказанные расхождения по текущему заданию. Публичные тесты в rust/e2e/tests/model-context, примеры D49–60, driver в tests/agent-context.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/model.ts:102–175,188–226, state.ts:191–270, plugin/host.ts:237–258. Общие наблюдения specs/evidence/rust-m0r2-plugin-success/editor-catalog-v232/runtime65 и domain-v232/runtime36. Сверить ID с specs/evidence/rust-m5/6-011 и 6-012.

## Tasks & Acceptance

Implementer работает только с активным ID по заданию из context. Последующие строки выдаёт координатор по одной с отдельными заданиями specs/rust-m5-model-context-dNN-*.md. Tester владеет файлами ниже и соседними dNN*.ts. Координатор проверяет CLI, регрессии, ревью и сохраняет отдельные акты и коммиты.

- [x] M5.09.r.editor.model.provider.get.transform-order — rust/e2e/tests/model-context/test_d73.py — проверить порядок Promise
- [x] M5.09.r.editor.model.provider.get.error — rust/e2e/tests/model-context/test_d74.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.provider.get.scope — rust/e2e/tests/model-context/test_d75.py — проверить область Effect
- [x] M5.10.r.editor.model.provider.get.finalizer — rust/e2e/tests/model-context/test_d76.py — проверить финализацию Effect
- [x] M5.09.r.editor.model.provider.list.transform-order — rust/e2e/tests/model-context/test_d77.py — проверить порядок Promise
- [x] M5.09.r.editor.model.provider.list.error — rust/e2e/tests/model-context/test_d78.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.provider.list.scope — rust/e2e/tests/model-context/test_d79.py — проверить область Effect
- [x] M5.10.r.editor.model.provider.list.finalizer — rust/e2e/tests/model-context/test_d80.py — проверить финализацию Effect

- Given регистрации A, B и C, when CLI вызывает RPC перезагрузки и чтения, then полные значения и порядок совпадают с матрицей, снятие B оставляет AC.
- Given сбойное преобразование, when здоровый плагин повторяет чтение и reload, then частичные изменения исчезают, здоровый RPC работает, виновник отключён и закрыт один раз.
- Given вложенная область B, when она завершается успешно, ошибкой или прерыванием, then выборка восстанавливается, причина сохраняется и финализаторы вызываются однократно до EOF.

## Spec Change Log

## Review Triage Log

### 2026-12-29 — Review pass

- verdicts: 13 findings — high 0, medium 5, low 5, false 3, maybe-false 0
- findings:
  - [false] [reject] Начальная последовательность D73 и D77 относится к активации. Число применений свободно до первого стабильного чтения. Последующие вызовы измеряются полностью.
  - [false] [reject] В Effect действует та же граница активации. В D75, D76, D79 и D80 проверены точные последовательности после неё.
  - [medium] [patch] В D73–76 сохранены и проверены ссылки на provider, models и sourceConnection после правок.
  - [low] [patch] В D77–80 после каждой правки проверены оба ранних списка и новый массив.
  - [medium] [patch] В D73–76 поиск активного, недоступного и неизвестного провайдера проверен до первого перечисления.
  - [medium] [patch] В D74 и D78 добавлен независимый журнал входов ping, после отключения новых записей нет.
  - [false] [reject] Таймер ожидания асинхронной очистки запускается после ответа reload. У самого RPC отдельный лимит 5000 мс, как в D54.
  - [medium] [patch] Между снятием преобразования модели и провайдера проверены обе выдачи, включая исходные z и i.
  - [low] [patch] После восстановления сверены входы и счётчики.
  - [low] [patch] Для всех актов добавлены путь и SHA-256 наблюдения runtime65.
  - [low] [patch] В инструкцию воспроизведения добавлена сверка revision и хешей тестов.
  - [medium] [patch] Пробел в проверках прямого get устранён проверкой ссылок до первого list и после него.
  - [low] [patch] Восстановление второго массива после изменений проверено во всех сценариях list.


## Verification

Из rust/e2e запускать python3 -m unittest discover -s tests/model-context -p 'test_dNN.py' -v для каждой строки со своим номером, с PYTHONPATH=tests/agent-context. В конце проверить все тесты текущего раздела. Проверить типы фикстур и bun run check. При неизменных пакетах, мосте и CLI сверить хеши и использовать успешные регрессии D49 из попытки 13. При изменениях повторить затронутые проверки. Все обязательные проверки должны пройти.

### Акты E6-D8

- [D73 · M5.09.r.editor.model.provider.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.get.transform-order/attempt-01.json) · 1/14 · `0741f092ade4378f864b78e64e7df9d184f07734` · Проверены get, идентичность записей и порядок карт трёх провайдеров, исключение Y и сохранность исходных данных.
- [D74 · M5.09.r.editor.model.provider.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.get.error/attempt-01.json) · 1/14 · `aee762a3a2d61575da6cd778c97f7f1f1712b743` · После отказа get сохранил исходные записи, незавершённые правки отменены, очистка однократная.
- [D75 · M5.10.r.editor.model.provider.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.get.scope/attempt-01.json) · 1/14 · `89e5c9f7e1b9575145c137f4308c5ef7ea005664` · При выходе из области B подтверждена сохранность X/W/Y и возврат i.
- [D76 · M5.10.r.editor.model.provider.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.get.finalizer/attempt-01.json) · 1/14 · `b64cf2a067bd70de6094b78ca0f9a2662f0ad88c` · Ошибка и прерывание не изменили исходные записи. Закрытие проверено в двух процессах.
- [D77 · M5.09.r.editor.model.provider.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.list.transform-order/attempt-01.json) · 1/14 · `9f21f838f4cc5768c5e23ebac2356090484c2dd5` · Проверены независимые массивы X/W/Y и сохранность исходных ссылок и карт после изменения и удаления.
- [D78 · M5.09.r.editor.model.provider.list.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.list.error/attempt-01.json) · 1/14 · `111f3231715805f33f647e211330ca2f8436d58a` · Проверены карты провайдеров, все промежуточные входы, диагностика и восстановление.
- [D79 · M5.10.r.editor.model.provider.list.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.list.scope/attempt-01.json) · 1/14 · `26d31428f4fb5be1d7bf92086096f04e2558aac5` · Снятие B возвращает i и не заменяет исходные записи провайдеров.
- [D80 · M5.10.r.editor.model.provider.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.list.finalizer/attempt-01.json) · 1/14 · `24b5c032bf7f26eef59567888cc8b6d786c9e1ff` · Два завершения области подтверждают сохранность исходных карт и однократное закрытие.

### Повторная приёмка

- [D73 · M5.09.r.editor.model.provider.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.get.transform-order/attempt-02.json) · 2/14 · `cb1090bf73019594c98594d88d7dc851a9ba24f4` · Подтверждён прямой get до list, сохранены ссылки на вложенные поля.
- [D74 · M5.09.r.editor.model.provider.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.get.error/attempt-02.json) · 2/14 · `185bebfd9341a7adec340415eb8bb1bb227b5657` · Проверены прямой get, журнал ping до EOF и каталог между снятиями регистраций.
- [D75 · M5.10.r.editor.model.provider.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.get.scope/attempt-02.json) · 2/14 · `86375a64a4c7dce40c31aa37a42994b71ce2f088` · В Effect проверены прямой get до list, исходное содержимое и ссылки после каждой правки.
- [D76 · M5.10.r.editor.model.provider.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.get.finalizer/attempt-02.json) · 2/14 · `b8ab5fb7f862b8a9d2fc2801927f77ceceead0e8` · В обоих сценариях get проверен до list и после правок вместе с вложенными ссылками.
- [D77 · M5.09.r.editor.model.provider.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.list.transform-order/attempt-02.json) · 2/14 · `d6af7b33b6db46a11776faa4591f1ca15bf87118` · После каждой правки проверены оба ранее полученных массива и свежий список.
- [D78 · M5.09.r.editor.model.provider.list.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.provider.list.error/attempt-02.json) · 2/14 · `f6d62ebb0016c20601a27f60b1184d0758acc667` · Проверены оба исходных списка, отсутствие входов в ping и промежуточный каталог.
- [D79 · M5.10.r.editor.model.provider.list.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.list.scope/attempt-02.json) · 2/14 · `6c7688c5372c178bb60863fc6f3af70b4edb0036` · Проверена неизменность обеих ранее полученных выборок до и после снятия регистрации.
- [D80 · M5.10.r.editor.model.provider.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.provider.list.finalizer/attempt-02.json) · 2/14 · `da4cca71c3ac792c55d6d81da258ad4382e43d4b` · Проверены оба ранее полученных массива после каждой правки при отказе и прерывании.

## Auto Run Result

Приняты все 8 строк E6-D8. В epic-six добавлены публичные тесты и плагины в rust/e2e/tests/model-context, итоговая ревизия `da4cca71c3ac792c55d6d81da258ad4382e43d4b`. Акты перечислены выше. В rust-foundation обновлены задания, журнал и спецификация эпика, счётчик попыток и родительские статусы.

Проверки типов плагинов и 10 сценариев CLI раздела прошли. В конце каждого изолированного прогона остался только ps. В epic-six прошёл bun run check, 35 задач. Для неизменных CLI, моста и пакетов повторно использованы регрессии D49 попытки 13 после сверки хешей. [Проверки](../../../../../specs/evidence/rust-m5/e6-d8-checks.json) и [журналы](../../../../../specs/evidence/rust-m5/e6-d8-logs.tar.gz).

Использовано 16 попыток. Остатки из 14 по ID: D73 — 12, D74 — 12, D75 — 12, D76 — 12, D77 — 12, D78 — 12, D79 — 12, D80 — 12. Активных попыток нет.

После первого прогона расширены проверки во всех восьми строках. Из 13 замечаний исправлено 5 medium и 5 low, 3 отклонены по причинам выше. Высоких и отложенных нет. Повторный запуск десяти сценариев прошёл. Рекомендуется ревью при изменении механизма загрузки плагинов из-за возможного изменения границы завершения асинхронного отключения.
