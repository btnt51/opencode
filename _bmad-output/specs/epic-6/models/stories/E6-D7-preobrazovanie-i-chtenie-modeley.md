---
title: 'Преобразование и чтение моделей'
type: chore
created: '2026-12-29'
status: done
baseline_revision: 5317200f23180585bf526665fc179be7dd601fa3
review_loop_iteration: 0
followup_review_recommended: true
product_baseline: bfe8200bfb458f62720ed6c75ee4a191fa093162
context: ['specs/rust-m5-model-context-d61-implementation-v1.1.md']
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

До этого запуска совместимость методов раздела E6-D7 с Original не подтверждена отдельно. Проверить синхронные операции редактора в неизменённых Promise и Effect плагинах через публичный Rust CLI.

## Boundaries & Constraints

Только строки E6-D7 по порядку, одна активная попытка, максимум 14 на ID. Linux ARM64, изоляция M4, без внешней сети и реальных секретов. Сохранить неизменённые плагины и клиент. Не менять Original.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| transform | обработчики A,B,C | исходная модель меняется последовательно | неудачный обработчик исключается с владельцем |
| get | ID провайдера и модели | изменяемый объект до наследования | отсутствующая запись даёт undefined |
| list | все или один провайдер | порядок вставки с отключёнными моделями доступных провайдеров | отсутствующий провайдер даёт пустой массив |

</intent-contract>

## Code Map

- В epic-six проверять rust/bridge-host/sdk.ts:306–340, packages/core/src/model.ts:85–157 и plugin/host.ts. Исправлять только доказанные расхождения по текущему заданию. Публичные тесты в rust/e2e/tests/model-context, примеры D49–60, driver в tests/agent-context.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/model.ts:102–175,188–226, state.ts:191–270, plugin/host.ts:237–258. Общие наблюдения specs/evidence/rust-m0r2-plugin-success/editor-catalog-v232/runtime65 и domain-v232/runtime36. Сверить ID с specs/evidence/rust-m5/6-011 и 6-012.

## Tasks & Acceptance

Implementer работает только с активным ID по заданию из context. Последующие строки выдаёт координатор по одной с отдельными заданиями specs/rust-m5-model-context-dNN-*.md. Tester владеет файлами ниже и соседними dNN*.ts. Координатор проверяет CLI, регрессии, ревью и сохраняет отдельные акты и коммиты.

- [x] M5.09.r.model.transform.transform-order — rust/e2e/tests/model-context/test_d61.py — проверить порядок Promise
- [x] M5.09.r.model.transform.error — rust/e2e/tests/model-context/test_d62.py — проверить ошибку Promise
- [x] M5.10.r.model.transform.scope — rust/e2e/tests/model-context/test_d63.py — проверить область Effect
- [x] M5.10.r.model.transform.finalizer — rust/e2e/tests/model-context/test_d64.py — проверить финализацию Effect
- [x] M5.09.r.editor.model.get.transform-order — rust/e2e/tests/model-context/test_d65.py — проверить порядок Promise
- [x] M5.09.r.editor.model.get.error — rust/e2e/tests/model-context/test_d66.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.get.scope — rust/e2e/tests/model-context/test_d67.py — проверить область Effect
- [x] M5.10.r.editor.model.get.finalizer — rust/e2e/tests/model-context/test_d68.py — проверить финализацию Effect
- [x] M5.09.r.editor.model.list.transform-order — rust/e2e/tests/model-context/test_d69.py — проверить порядок Promise
- [x] M5.09.r.editor.model.list.error — rust/e2e/tests/model-context/test_d70.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.list.scope — rust/e2e/tests/model-context/test_d71.py — проверить область Effect
- [x] M5.10.r.editor.model.list.finalizer — rust/e2e/tests/model-context/test_d72.py — проверить финализацию Effect

- Given регистрации A, B и C, when CLI вызывает RPC перезагрузки и чтения, then полные значения и порядок совпадают с матрицей, снятие B оставляет AC.
- Given сбойное преобразование, when здоровый плагин повторяет чтение и reload, then частичные изменения исчезают, здоровый RPC работает, виновник отключён и закрыт один раз.
- Given вложенная область B, when она завершается успешно, ошибкой или прерыванием, then выборка восстанавливается, причина сохраняется и финализаторы вызываются однократно до EOF.

## Spec Change Log

## Review Triage Log

### 2026-12-29 — Review pass

- verdicts: 13 findings — high 0, medium 6, low 4, false 3, maybe-false 0
- findings:
  - [medium] [patch] В D62, D66, D70 после снятия оставшихся регистраций сверены оба полных исходных ответа.
  - [false] [reject] Пять секунд отсчитываются после ответа reload по принятой границе D54. Для самого вызова действует отдельный лимит 5000 мс.
  - [medium] [patch] Непосредственно до следующего reload и после него проверены status, неизменный ref, активность второго плагина и отказ ping первого.
  - [medium] [patch] Независимая запись каждого входа после arm подтверждает отсутствие повторных запусков A и B вплоть до EOF.
  - [false] [reject] Первое чтение заканчивает настройку, когда разрешены дополнительные вызовы. После него каждое стабильное чтение проверяется без сброса.
  - [medium] [patch] В сценариях Promise фиксируется счётчик провайдера при стабилизации, проверяется при чтении и reload.
  - [low] [patch] Сохранены копии всех входов X/W/Y, включая недоступные модели.
  - [medium] [patch] В D65–D68 добавлены модели с одинаковым ключом у двух доступных провайдеров, проверены разные ссылки и изоляция изменений.
  - [low] [patch] В D69–D72 проверено совпадение ссылок оставшихся записей после удаления в пределах одного применения.
  - [low] [patch] В акты D61 добавлены ссылки на журналы и доступные хеши. Исходная версия теста до исправления в первой попытке не сохранилась.
  - [low] [patch] В отчёт добавлены порядок восстановления скриптов, коды завершения и число проверок.
  - [medium] [patch] Все три вызова здорового обработчика после исключения проверяют полный вход до собственного изменения, включая промежуточный проход.
  - [false] [reject] Публичный статус возвращает фиксированное сообщение и ref. Текст исключения остаётся в журнале. D62, D66 и D70 проверяют точное сообщение и стабильность ref.


## Verification

Из rust/e2e запускать python3 -m unittest discover -s tests/model-context -p 'test_dNN.py' -v для каждой строки со своим номером, с PYTHONPATH=tests/agent-context. В конце проверить все тесты текущего раздела. Проверить типы фикстур и bun run check. При неизменных пакетах, мосте и CLI сверить хеши и использовать успешные регрессии D49 из попытки 13. При изменениях повторить затронутые проверки. Все обязательные проверки должны пройти.

### Акты E6-D7

- [D61 · M5.09.r.model.transform.transform-order](../../../../../specs/evidence/rust-m5/6-011.model.transform.transform-order/attempt-03.json) · 3/14 · `0d7bac0118085f75e6165fc673758d8b0387fe18` · Порядок ABC, снятие B и восстановление подтверждены. Маркер проверяется сразу при возврате dispose.
- [D62 · M5.09.r.model.transform.error](../../../../../specs/evidence/rust-m5/6-011.model.transform.error/attempt-01.json) · 1/14 · `5f2ac4bead349446095ef3095f00b50cc5178807` · Исключение отменило оба обработчика владельца. Подтверждены сохранение здорового плагина и однократная очистка.
- [D63 · M5.10.r.model.transform.scope](../../../../../specs/evidence/rust-m5/6-012.model.transform.scope/attempt-01.json) · 1/14 · `9477a0380118c7f60a1d12fce3e5c0256fe01ecf` · Успешный выход из области B восстановил A и порядок AC. Маркеры и исходный каталог проверены.
- [D64 · M5.10.r.model.transform.finalizer](../../../../../specs/evidence/rust-m5/6-012.model.transform.finalizer/attempt-01.json) · 1/14 · `f7b5c72cfd443b9d310f1db1904a6040e3c5fcad` · Два процесса подтвердили исходную причину ошибки, прерывание, снятие B и однократное закрытие.
- [D65 · M5.09.r.editor.model.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.get.transform-order/attempt-01.json) · 1/14 · `812f6b6712d6ce5df64e3c6bc99811646c24c257` · Проверены get, повторные промахи, общие объекты с list, удаление и возврат i.
- [D66 · M5.09.r.editor.model.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.get.error/attempt-01.json) · 1/14 · `af78ddbc608ea4f709f589c5b1b9ac35f3913174` · После исключения отменены изменение z через get и удаление i, здоровый RPC сохранился.
- [D67 · M5.10.r.editor.model.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.get.scope/attempt-01.json) · 1/14 · `a21218f59d190482d1d09a4ec4cacde6e4cc389f` · Подтверждены идентичность get и list и возврат i после автоматического снятия B.
- [D68 · M5.10.r.editor.model.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.get.finalizer/attempt-01.json) · 1/14 · `c25d4ebc24c21c7e54d4b61f720bea9f97cb7420` · После ошибки и прерывания get возвращает исходную i и изменение A. Причины сохранены.
- [D69 · M5.09.r.editor.model.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.list.transform-order/attempt-01.json) · 1/14 · `91d49623c3f390b969820b86845f71f32bffd884` · Проверены порядок по провайдерам, фильтры, свежие массивы, общие записи и восстановление i.
- [D70 · M5.09.r.editor.model.list.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.list.error/attempt-01.json) · 1/14 · `44e734d3273951e441ae8a2ba0a3ded1ebdafb87` · При исключении отменены частичные изменения, возвращён состав списка и сохранён здоровый обработчик.
- [D71 · M5.10.r.editor.model.list.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.list.scope/attempt-01.json) · 1/14 · `378c59d606ddaabd5ee9810beb56e55b1c442d4e` · Закрытие области B восстановило i, проверены полные значения и ранний массив.
- [D72 · M5.10.r.editor.model.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.list.finalizer/attempt-01.json) · 1/14 · `7c4bb509eece2f93cd6a3c15e6e5b68f7a82bfa7` · Два завершения области подтверждают восстановление полного списка и однократное закрытие.

### Повторная приёмка

- [D61 · M5.09.r.model.transform.transform-order](../../../../../specs/evidence/rust-m5/6-011.model.transform.transform-order/attempt-04.json) · 4/14 · `bc945ca8914a0b082bad7f77f6c0177f31e9761c` · Подтверждена неизменность счётчика провайдера при reload и чтениях.
- [D62 · M5.09.r.model.transform.error](../../../../../specs/evidence/rust-m5/6-011.model.transform.error/attempt-02.json) · 2/14 · `1a7da0e5c7b5b471b640cb259291de2282edf009` · Проверены все входы здорового обработчика, прекращение вызовов A/B, стабильность ref и восстановление.
- [D65 · M5.09.r.editor.model.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.get.transform-order/attempt-02.json) · 2/14 · `982073f5ce1a20e3bd31dc718fa5aed2d6da8166` · Различены X/z и W/z, проверены все входные записи и число вызовов провайдера.
- [D66 · M5.09.r.editor.model.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.get.error/attempt-02.json) · 2/14 · `ee767281dca66f54afa628168974bf0a9ec854ef` · Проверены X/z и W/z, все промежуточные входы при откате, ref и отключение виновника.
- [D67 · M5.10.r.editor.model.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.get.scope/attempt-02.json) · 2/14 · `e64e648a5fcf7b43467830241f0c0d646f17fa22` · Доказано разделение X/z и W/z при выходе из области и неизменность всех входов.
- [D68 · M5.10.r.editor.model.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.get.finalizer/attempt-02.json) · 2/14 · `b961a75eb940ac6004ef5bf60ddec6f0eadb1602` · Проверена независимость одноимённых моделей у разных провайдеров при ошибке и прерывании.
- [D69 · M5.09.r.editor.model.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.list.transform-order/attempt-02.json) · 2/14 · `20af1f3e9775a7c750fdfa9b6e90600470166c39` · Идентичность оставшихся объектов подтверждена после удаления, повторных вызовов провайдера нет.
- [D70 · M5.09.r.editor.model.list.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.list.error/attempt-02.json) · 2/14 · `9aa7280edf6e6908e062f46f50c240d03726c19e` · Проверены оставшиеся объекты, входы после сбоя, порядок A/B и неизменный ref.
- [D71 · M5.10.r.editor.model.list.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.list.scope/attempt-02.json) · 2/14 · `dcc17c6ced8ea0ede0c7d5349453f3ed868a526a` · После удаления i оставшиеся z,d,a идентичны исходным записям в общем и отфильтрованных списках.
- [D72 · M5.10.r.editor.model.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.list.finalizer/attempt-02.json) · 2/14 · `86e70c44e14a32bd5527e24dc2797501124ad939` · В обоих процессах проверены ссылки на оставшиеся записи после удаления и однократное закрытие.

## Auto Run Result

Приняты все 12 строк E6-D7. В epic-six добавлены публичные тесты и плагины в rust/e2e/tests/model-context, итоговая ревизия `86e70c44e14a32bd5527e24dc2797501124ad939`. Акты перечислены выше. В rust-foundation обновлены задания, журнал и спецификация эпика, счётчик попыток и родительские статусы.

Проверки типов плагинов и 15 сценариев CLI раздела прошли. В конце каждого изолированного прогона остался только ps. В epic-six прошёл bun run check, 35 задач. Для неизменных CLI, моста и пакетов повторно использованы регрессии D49 попытки 13 после сверки хешей. [Проверки](../../../../../specs/evidence/rust-m5/e6-d7-checks.json) и [журналы](../../../../../specs/evidence/rust-m5/e6-d7-logs.tar.gz).

Использованы 24 попытки. Остатки по ID из 14 — D61 — 10, D62 — 12, D63 — 13, D64 — 13, D65 — 12, D66 — 12, D67 — 12, D68 — 12, D69 — 12, D70 — 12, D71 — 12, D72 — 12. Активных попыток нет.

После первого прогона расширены проверки в десяти строках. В 13 замечаниях исправлено 6 medium и 4 low, 3 отклонены по причинам выше, high и отложенных нет. Повторный запуск 15 сценариев прошёл. В D61 первый неуспешный вариант теста не сохранился, его журнал находится в архиве. Дополнительное ревью рекомендуется при изменении механизма уведомлений из-за зависимости проверок от числа повторных вызовов.
