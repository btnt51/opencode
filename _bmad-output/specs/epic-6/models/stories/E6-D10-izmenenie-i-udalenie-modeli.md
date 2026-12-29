---
title: 'Изменение и удаление модели'
type: chore
created: '2026-12-29'
status: done
baseline_revision: db4b72c4eb3f9b71e36c678710f37eca997de882
review_loop_iteration: 0
followup_review_recommended: true
product_baseline: 74033fb21cd8a78e0b316b475817ac40489df864
context: ['specs/rust-m5-model-context-d89-implementation-v1.0.md']
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

До этого запуска совместимость методов раздела E6-D10 с Original не подтверждена отдельно. Проверить синхронные операции редактора в неизменённых Promise и Effect плагинах через публичный Rust CLI.

## Boundaries & Constraints

Только строки E6-D10 по порядку, одна активная попытка, максимум 14 на ID. Linux ARM64, изоляция M4, без внешней сети и реальных секретов. Сохранить неизменённые плагины и клиент. Не менять Original.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| update | X/z или X/t | обновить или создать в X | Y и неизвестный провайдер пропускаются |
| remove | X/z, X/i | удалить только указанную модель | повтор безопасен, W/z сохраняется |

</intent-contract>

## Code Map

- В epic-six проверять rust/bridge-host/sdk.ts:306–340, packages/core/src/model.ts:85–157 и plugin/host.ts. Исправлять только доказанные расхождения по текущему заданию. Публичные тесты в rust/e2e/tests/model-context, примеры D49–60, driver в tests/agent-context.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/model.ts:102–175,188–226, state.ts:191–270, plugin/host.ts:237–258. Общие наблюдения specs/evidence/rust-m0r2-plugin-success/editor-catalog-v232/runtime65 и domain-v232/runtime36. Сверить ID с specs/evidence/rust-m5/6-011 и 6-012.

## Tasks & Acceptance

Implementer работает только с активным ID по заданию из context. Последующие строки выдаёт координатор по одной с отдельными заданиями specs/rust-m5-model-context-dNN-*.md. Tester владеет файлами ниже и соседними dNN*.ts. Координатор проверяет CLI, регрессии, ревью и сохраняет отдельные акты и коммиты.

- [x] M5.09.r.editor.model.update.transform-order — rust/e2e/tests/model-context/test_d89.py — проверить порядок Promise
- [x] M5.09.r.editor.model.update.error — rust/e2e/tests/model-context/test_d90.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.update.scope — rust/e2e/tests/model-context/test_d91.py — проверить область Effect
- [x] M5.10.r.editor.model.update.finalizer — rust/e2e/tests/model-context/test_d92.py — проверить финализацию Effect
- [x] M5.09.r.editor.model.remove.transform-order — rust/e2e/tests/model-context/test_d93.py — проверить порядок Promise
- [x] M5.09.r.editor.model.remove.error — rust/e2e/tests/model-context/test_d94.py — проверить ошибку Promise
- [x] M5.10.r.editor.model.remove.scope — rust/e2e/tests/model-context/test_d95.py — проверить область Effect
- [x] M5.10.r.editor.model.remove.finalizer — rust/e2e/tests/model-context/test_d96.py — проверить финализацию Effect

- Given регистрации A, B и C, when CLI вызывает RPC перезагрузки и чтения, then полные значения и порядок совпадают с матрицей, снятие B оставляет AC.
- Given сбойное преобразование, when здоровый плагин повторяет чтение и reload, then частичные изменения исчезают, здоровый RPC работает, виновник отключён и закрыт один раз.
- Given вложенная область B, when она завершается успешно, ошибкой или прерыванием, then выборка восстанавливается, причина сохраняется и финализаторы вызываются однократно до EOF.

## Spec Change Log

## Review Triage Log

### 2026-12-29 — Review pass
- verdicts: 15 findings — high 0, medium 7, low 4, false 4, maybe-false 0
- findings:
  - `[low]` `[patch]` После перенаправления добавлена проверка отсутствия X/redirect и W/redirect.
  - `[low]` `[patch]` Полные списки X и W сверяются отдельно при создании моделей.
  - `[medium]` `[patch]` Для проверки позиции t добавлена следующая запись u того же провайдера.
  - `[low]` `[patch]` Отдельный наблюдатель повторяет поиск отсутствующих записей у Y и неизвестного провайдера.
  - `[medium]` `[patch]` В Effect проверен тип массива data до сохранения исходных ответов и при восстановлении.
  - `[false]` `[reject]` baselineMatches проверяет адрес, а полные исходные ответы сохранены независимо до регистрации и сравниваются после её снятия. Во время восстановления ожидаются данные с вкладом здорового плагина, которые проверены отдельно.
  - `[false]` `[reject]` Пять секунд отсчитываются от возврата первого RPC reload по D82. На сам вызов действует отдельный таймаут.
  - `[low]` `[patch]` Для промежуточного успешного ping проверяется ровно один новый вход в журнале.
  - `[medium]` `[patch]` Общая последовательность входов после arm сверяется на границах двух перезагрузок.
  - `[medium]` `[patch]` В D89/D93 регистрации создаются один раз для двух последовательных reload с ABC.
  - `[false]` `[reject]` Контракт проверяет результат к выходу из области. Порядок независимых финализаторов внутри области не заявлен и не нужен вызывающему коду.
  - `[medium]` `[patch]` Повторная правка t при наличии u проверяется также следующим преобразованием. Это та же причина, что в третьей строке.
  - `[medium]` `[patch]` Проверена идентичность W/z при повторных lookup и чтении списков внутри применения.
  - `[medium]` `[patch]` Для remove проверяется получение новых массивов общего списка и списков провайдеров даже без изменения состава.
  - `[false]` `[reject]` По восьми строкам SPEC.md проверяется публичный API редактора плагинов. Пользовательские команды в раздел не входят.


## Verification

Из rust/e2e запускать python3 -m unittest discover -s tests/model-context -p 'test_dNN.py' -v для каждой строки со своим номером, с PYTHONPATH=tests/agent-context. В конце проверить все тесты текущего раздела. Проверить типы фикстур и bun run check. При неизменных пакетах, мосте и CLI сверить хеши и использовать успешные регрессии D49 из попытки 13. При изменениях повторить затронутые проверки. Все обязательные проверки должны пройти.

### Акты E6-D10

- [D89 · M5.09.r.editor.model.update.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.update.transform-order/attempt-02.json) · 2/14 · `e930805509a6fc266991ce6d5bdf8fac36a07b99` · Проверены правка вложенного поля, идентификаторы, создание и повторное обновление, недоступные провайдеры, ABC/AC и восстановление.
- [D90 · M5.09.r.editor.model.update.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.update.error/attempt-01.json) · 1/14 · `113d0b314a0830f5702e475a5d02a0a4943fcdd9` · Два сценария подтвердили откат частичной правки X/z, вклад W/z, диагностику, отказ ping и восстановление.
- [D91 · M5.10.r.editor.model.update.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.update.scope/attempt-01.json) · 1/14 · `4b039912832c63c2c1bc5b4c84e557a3568b8835` · Проверены создание, повторная правка, сохранение карт, снятие B и восстановление полных ответов.
- [D92 · M5.10.r.editor.model.update.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.update.finalizer/attempt-01.json) · 1/14 · `c29b0cc0a9c75a3821182bccc3cfeccc66d5406d` · В двух процессах проверены ошибка и прерывание, снятие B, полное восстановление и однократное закрытие.
- [D93 · M5.09.r.editor.model.remove.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.remove.transform-order/attempt-02.json) · 2/14 · `5c36e9861668c6acb8e1ce43d68ed70d0dab334e` · Проверены повторное удаление, неизменность ранних массивов, ссылки, создание в конце группы, ABC/AC и очистка.
- [D94 · M5.09.r.editor.model.remove.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.remove.error/attempt-01.json) · 1/14 · `c1afae62098acef935044afa2aeca1b85e31a9ed` · В двух сценариях проверены матрица удаления, откат X/z, X/i, X/d, сохранение вклада W/z и отсутствие входов после отказа ping.
- [D95 · M5.10.r.editor.model.remove.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.remove.scope/attempt-01.json) · 1/14 · `daf96cc7442a5b04d7c61da78afb3d9676d23332` · Проверены ссылки, удаление и повторное создание, восстановление X/i после B и X/z после A, маркеры и EOF.
- [D96 · M5.10.r.editor.model.remove.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.remove.finalizer/attempt-01.json) · 1/14 · `50d77dbd3880af9f4cfbed307bdcd28f85c4effa` · Подтверждены ошибка и прерывание, восстановление X/i и X/z. Повторно прошли 12 сценариев раздела и bun run check.

### Повторная приёмка

- [D89 · M5.09.r.editor.model.update.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.update.transform-order/attempt-03.json) · 3/14 · `9e9c7844722ac02c583672367002e987c79d5b06` · Проверены исходные массивы и позиция X/t перед X/u при повторном обновлении, ссылки W/z и отсутствующие адреса. Два reload дали ABC без новых регистраций.
- [D90 · M5.09.r.editor.model.update.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.update.error/attempt-02.json) · 2/14 · `852f2fbf202650203867273c27c27185e455ce4c` · Проверены исходные массивы и позиция X/t перед X/u при повторном обновлении, ссылки W/z и отсутствующие адреса. Проверены общий журнал входов и ping.
- [D91 · M5.10.r.editor.model.update.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.update.scope/attempt-02.json) · 2/14 · `6c820b3f18fc58c2eeb3cf78eeae3b41ffe807b6` · Проверены исходные массивы и позиция X/t перед X/u при повторном обновлении, ссылки W/z и отсутствующие адреса.
- [D92 · M5.10.r.editor.model.update.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.update.finalizer/attempt-02.json) · 2/14 · `6c3de0a2a9404e592087dc60a3b270456d9d061e` · Проверены исходные массивы и позиция X/t перед X/u при повторном обновлении, ссылки W/z и отсутствующие адреса.
- [D93 · M5.09.r.editor.model.remove.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.model.remove.transform-order/attempt-03.json) · 3/14 · `25f9230140051acb24cd91f782db22532a74e315` · Проверены исходные массивы и свежие массивы списков и ссылки выживших моделей. Два reload дали ABC без новых регистраций.
- [D94 · M5.09.r.editor.model.remove.error](../../../../../specs/evidence/rust-m5/6-011.editor.model.remove.error/attempt-02.json) · 2/14 · `9ddb80f4e89cc2c3ba61470a0185a282790a7670` · Проверены исходные массивы и свежие массивы списков и ссылки выживших моделей. Проверены общий журнал входов и ping.
- [D95 · M5.10.r.editor.model.remove.scope](../../../../../specs/evidence/rust-m5/6-012.editor.model.remove.scope/attempt-02.json) · 2/14 · `36f828c792cb0c3c77672abfeb61d51ae8a658e5` · Проверены исходные массивы и свежие массивы списков и ссылки выживших моделей.
- [D96 · M5.10.r.editor.model.remove.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.model.remove.finalizer/attempt-02.json) · 2/14 · `f3c9b0c0e462fbcc438289a726d161f8c18bff3b` · Проверены исходные массивы и свежие массивы списков и ссылки выживших моделей.

## Auto Run Result

Приняты все 8 строк E6-D10. В epic-six добавлены публичные тесты и плагины в rust/e2e/tests/model-context, итоговая ревизия `f3c9b0c0e462fbcc438289a726d161f8c18bff3b`. Акты перечислены выше. В rust-foundation обновлены задания, журнал и спецификация эпика, счётчик попыток и родительские статусы.

Проверки типов плагинов и 12 сценариев CLI раздела прошли. В конце каждого изолированного прогона остался только ps. В epic-six прошёл bun run check, 35 задач. Для неизменных CLI, моста и пакетов повторно использованы регрессии D49 попытки 13 после сверки хешей. [Проверки](../../../../../specs/evidence/rust-m5/e6-d10-checks.json) и [журналы](../../../../../specs/evidence/rust-m5/e6-d10-logs.tar.gz).

Использовано 18 попыток. Остатки из 14 по ID: D89 — 11, D90 — 12, D91 — 12, D92 — 12, D93 — 11, D94 — 12, D95 — 12, D96 — 12. Активных попыток нет.

Исправлены 6 групп средней важности и 4 низкой. Отложенных замечаний нет. Причины четырёх отклонений записаны в Review Triage Log. Повторно проверены все восемь дельт. Рекомендуется дополнительное ревью обработки промежуточного успешного ping при изменении механизма отключения. Такой ответ зависит от времени снятия регистрации и может отсутствовать в конкретном прогоне.
