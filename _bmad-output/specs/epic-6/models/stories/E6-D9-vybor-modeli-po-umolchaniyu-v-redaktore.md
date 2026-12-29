---
title: 'Выбор модели по умолчанию в редакторе'
type: chore
created: '2026-12-29'
status: done
baseline_revision: ff747335221bd115aa1528644a58a667154ee542
review_loop_iteration: 0
followup_review_recommended: true
product_baseline: da4cca71c3ac792c55d6d81da258ad4382e43d4b
context: ['specs/rust-m5-model-context-d81-implementation-v1.0.md']
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

До этого запуска совместимость методов раздела E6-D9 с Original не подтверждена отдельно. Проверить синхронные операции редактора в неизменённых Promise и Effect плагинах через публичный Rust CLI.

## Boundaries & Constraints

Только строки E6-D9 по порядку, одна активная попытка, максимум 14 на ID. Linux ARM64, изоляция M4, без внешней сети и реальных секретов. Сохранить неизменённые плагины и клиент. Не менять Original.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| default.get | до и после установки | undefined либо запрошенная пара | отсутствие модели не меняет пару |
| default.set | выбор X/z, W/z и смена ID | последнее значение, возврат undefined | недоступный выбор сохраняется, публично выбирается f |

</intent-contract>

## Code Map

- В epic-six проверять rust/bridge-host/sdk.ts:306–340, packages/core/src/model.ts:85–157 и plugin/host.ts. Исправлять только доказанные расхождения по текущему заданию. Публичные тесты в rust/e2e/tests/model-context, примеры D49–60, driver в tests/agent-context.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/model.ts:102–175,188–226, state.ts:191–270, plugin/host.ts:237–258. Общие наблюдения specs/evidence/rust-m0r2-plugin-success/editor-catalog-v232/runtime65 и domain-v232/runtime36. Сверить ID с specs/evidence/rust-m5/6-011 и 6-012.

## Tasks & Acceptance

Implementer работает только с активным ID по заданию из context. Последующие строки выдаёт координатор по одной с отдельными заданиями specs/rust-m5-model-context-dNN-*.md. Tester владеет файлами ниже и соседними dNN*.ts. Координатор проверяет CLI, регрессии, ревью и сохраняет отдельные акты и коммиты.

- [x] M5.09.r.editor.model.default.get.transform-order — rust/e2e/tests/model-context/test_d81.py — проверить порядок Promise
- [x] M5.09.r.editor.model.default.get.error — rust/e2e/tests/model-context/test_d82.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.default.get.scope — rust/e2e/tests/model-context/test_d83.py — проверить область Effect
- [x] M5.10.r.editor.model.default.get.finalizer — rust/e2e/tests/model-context/test_d84.py — проверить финализацию Effect
- [x] M5.09.r.editor.model.default.set.transform-order — rust/e2e/tests/model-context/test_d85.py — проверить порядок Promise
- [x] M5.09.r.editor.model.default.set.error — rust/e2e/tests/model-context/test_d86.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.default.set.scope — rust/e2e/tests/model-context/test_d87.py — проверить область Effect
- [x] M5.10.r.editor.model.default.set.finalizer — rust/e2e/tests/model-context/test_d88.py — проверить финализацию Effect

- Given регистрации A, B и C, when CLI вызывает RPC перезагрузки и чтения, then полные значения и порядок совпадают с матрицей, снятие B оставляет AC.
- Given сбойное преобразование, when здоровый плагин повторяет чтение и reload, then частичные изменения исчезают, здоровый RPC работает, виновник отключён и закрыт один раз.
- Given вложенная область B, when она завершается успешно, ошибкой или прерыванием, then выборка восстанавливается, причина сохраняется и финализаторы вызываются однократно до EOF.

## Spec Change Log

## Review Triage Log

### 2026-12-29 — Review pass
- verdicts: 14 findings — high 0, medium 4, low 5, false 5, maybe-false 0
- findings:
  - `[false]` `[reject]` Срок начинается с возврата первого reload по D74/D78. Сам вызов ограничен отдельным таймаутом.
  - `[false]` `[reject]` До подтверждения отключения промежуточные успешные ping явно разрешены D74/D78.
  - `[medium]` `[patch]` Первый отказ мог скрыть вход обработчика. В D82/D86 журнал проверяется с первой отказавшей пробы.
  - `[low]` `[patch]` baselineMatches покрывал только location двух списков. Все три полных ответа проверены до настройки и при восстановлении.
  - `[low]` `[reject]` Для мутации самого location потребовалась бы отдельная проверка изменяемости контекста. Обычная смена пути обнаруживается сравнением каталога с workspace, мутация экземпляра во время выбора маловероятна.
  - `[medium]` `[patch]` Неподходящую пару теперь читает и следующее преобразование.
  - `[false]` `[reject]` Пустой каталог соответствует сценарию отсутствия кандидатов. Отдельно проверены неподходящие d и i и отсутствие их в chat. Дополнительная комбинация не демонстрирует расхождение.
  - `[false]` `[reject]` f уже добавлена после z, а W/z после f. Порядок вставки и выпуска различен, публичный список отсортирован.
  - `[low]` `[patch]` D82/D86 повторно сверяют записи после снятия провайдера матрицы.
  - `[low]` `[patch]` В акты неудачных попыток D83 добавлены хеши журналов и файлов, в том числе восстановленной по diff второй версии с проверенным ID Git.
  - `[low]` `[patch]` Инструкция воспроизведения дополнена сравнением дерева packages, включая client.
  - `[medium]` `[patch]` Скрытое изменение каталога при неподходящем выборе теперь обнаруживает сравнение всех пяти записей в восьми матрицах.
  - `[medium]` `[patch]` Пробел D85/D87 при повторной записи устранён проверкой полного editor.list после установки пары.
  - `[false]` `[reject]` Предмет E6-D9 в SPEC.md — API плагина. Интерфейс приложения и долговременное сохранение предпочтений в восемь строк не входят.


## Verification

Из rust/e2e запускать python3 -m unittest discover -s tests/model-context -p 'test_dNN.py' -v для каждой строки со своим номером, с PYTHONPATH=tests/agent-context. В конце проверить все тесты текущего раздела. Проверить типы фикстур и bun run check. При неизменных пакетах, мосте и CLI сверить хеши и использовать успешные регрессии D49 из попытки 13. При изменениях повторить затронутые проверки. Все обязательные проверки должны пройти.

### Акты E6-D9

- [D81 · M5.09.r.editor.model.default.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.get.transform-order/attempt-01.json) · 1/14 · `75577c2682ec63e093a74bb9f977b7515a5be198` · Проверены чтения пары, четыре неподходящих выбора, запасная модель, порядок ABC/AC и восстановление.
- [D82 · M5.09.r.editor.model.default.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.get.error/attempt-01.json) · 1/14 · `dd5a852db6192fc64dea7fc12bb5269c2ce185d5` · Два сценария прошли. Проверены откат X/i, повторный выбор X/z, сроки отключения, маркеры и EOF.
- [D83 · M5.10.r.editor.model.default.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.get.scope/attempt-03.json) · 3/14 · `7cbb0d75092889b213056e740db6dcc0707cadc1` · Проверены полный исходный и восстановленный default с ctx.location, переходы W/z → X/z → f и очистка области.
- [D84 · M5.10.r.editor.model.default.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.get.finalizer/attempt-01.json) · 1/14 · `65e15b8b1eaa82090c8e362328ef128b297084f6` · В двух процессах подтверждены ошибка и прерывание, снятие B, полное восстановление, маркеры и EOF.
- [D85 · M5.09.r.editor.model.default.set.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.set.transform-order/attempt-01.json) · 1/14 · `4bb9c158db1da2796898d185528164e4bf76430b` · Подтверждены повторная установка, замена модели и провайдера, чтение после записи, запасная модель и очистка.
- [D86 · M5.09.r.editor.model.default.set.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.set.error/attempt-01.json) · 1/14 · `8ec49af35719be07fbdafeee64bd2bd64d6fd985` · Два сценария подтвердили замены выбора, откат X/i, повторные входы, диагностику и восстановление всех ответов.
- [D87 · M5.10.r.editor.model.default.set.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.set.scope/attempt-01.json) · 1/14 · `7d0b845b40a5421e8953ddd64a593013992bcc65` · Проверены повторная запись, смена пары, снятие B при выходе и возврат к X/z, затем к f.
- [D88 · M5.10.r.editor.model.default.set.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.set.finalizer/attempt-01.json) · 1/14 · `0308fb8f6c44843920f72a1c781a96040b1b771c` · Подтверждены обе причины завершения и очистка. Повторно прошли 12 сценариев раздела и bun run check.

### Повторная приёмка

- [D81 · M5.09.r.editor.model.default.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.get.transform-order/attempt-02.json) · 2/14 · `2680d7fdbb7a5e357cc8cde5353685cb7714a26c` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы.
- [D82 · M5.09.r.editor.model.default.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.get.error/attempt-02.json) · 2/14 · `23c4390d701ea0894555296e90c893f8ae7647ca` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы. Журнал неизменен с первого отказа ping.
- [D83 · M5.10.r.editor.model.default.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.get.scope/attempt-04.json) · 4/14 · `d68c6fb300c4edcc17560c35b5d8318ffaa7cf60` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы.
- [D84 · M5.10.r.editor.model.default.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.get.finalizer/attempt-02.json) · 2/14 · `057da5e35e0c7079ca0b961470dfff650f68e814` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы.
- [D85 · M5.09.r.editor.model.default.set.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.set.transform-order/attempt-02.json) · 2/14 · `d187f8354fa8a0934ab1cd4871974e0e1ae755ff` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы.
- [D86 · M5.09.r.editor.model.default.set.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.default.set.error/attempt-02.json) · 2/14 · `24db8c4aeb875dd5407d5e520415c0c7cac92016` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы. Журнал неизменен с первого отказа ping.
- [D87 · M5.10.r.editor.model.default.set.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.set.scope/attempt-02.json) · 2/14 · `924bde152bf126fbb5057778249f53a7339c913e` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы.
- [D88 · M5.10.r.editor.model.default.set.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.default.set.finalizer/attempt-02.json) · 2/14 · `74033fb21cd8a78e0b316b475817ac40489df864` · Проверены полный каталог с отключённой моделью, пара в следующем преобразовании и исходные ответы.

## Auto Run Result

Приняты все 8 строк E6-D9. В epic-six добавлены публичные тесты и плагины в rust/e2e/tests/model-context, итоговая ревизия `74033fb21cd8a78e0b316b475817ac40489df864`. Акты перечислены выше. В rust-foundation обновлены задания, журнал и спецификация эпика, счётчик попыток и родительские статусы.

Проверки типов плагинов и 12 сценариев CLI раздела прошли. В конце каждого изолированного прогона остался только ps. В epic-six прошёл bun run check, 35 задач. Для неизменных CLI, моста и пакетов повторно использованы регрессии D49 попытки 13 после сверки хешей. [Проверки](../../../../../specs/evidence/rust-m5/e6-d9-checks.json) и [журналы](../../../../../specs/evidence/rust-m5/e6-d9-logs.tar.gz).

Использовано 18 попыток. Остатки из 14 по ID: D81 — 12, D82 — 12, D83 — 10, D84 — 12, D85 — 12, D86 — 12, D87 — 12, D88 — 12. Активных попыток нет.

Исправлены 3 группы средней важности и 4 низкой. Отложенных замечаний нет. Причины 6 отклонений приведены в Review Triage Log. Повторно проверены все восемь дельт. Рекомендуется дополнительная проверка поведения при одновременных запросах ping во время отключения плагина, поскольку проверки выполнялись последовательно.
