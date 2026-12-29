---
title: 'Список, перезагрузка и выбор модели'
type: chore
created: '2026-12-28'
status: done
baseline_revision: c57cd27ed85985601464888912cc3e49b17966a0
review_loop_iteration: 0
followup_review_recommended: true
product_baseline: 2854f24c9d1a54ce1ea6f6a6bc57eed7d78cc06f
context: ['specs/rust-m5-model-context-d49-implementation-v1.7.md']
warnings: [multiple-goals, oversized]
deferred:
  - summary: >-
      Отдельно проверить исключение модельных полей из настроек провайдера.
    evidence: >-
      D51 проверяет наследование, но не два поля, доступные только моделям.
    location: packages/schema/src/model-compatibility.ts
    severity: low
---

<intent-contract>

## Intent

Нужно установить совместимость методов контекста модели через Rust CLI. Для каждой строки E6-D6 сверить неизменённый плагин с закреплённым контрактом.

## Boundaries & Constraints

Linux ARM64, изоляция M4 без облака и секретов. По одной попытке и задаче одновременно, максимум 14 на ID. Не менять клиент и Original.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| list | группы типов | location и доступные модели по группам и убыванию даты с приоритетом бесплатных opencode | пустой фильтр означает chat, повторы исключены |
| reload | зарегистрированные преобразования | повтор в исходном порядке, undefined | после снятия остаются только активные |
| default | явный включённый chat | location и выбранная модель | иначе первая текстовая, при отсутствии undefined |

</intent-contract>

## Code Map

- В epic-six проверять передачу плагина в rust/bridge-host/sdk.ts:306–340 и main.ts, исправлять лишь доказанные расхождения. Тесты в rust/e2e/tests/model-context, образец D45 и driver в tests/agent-context.
- Original 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/plugin/host.ts:237–255, model.ts:187–310,327–350 и packages/plugin/src/promise/adapter.ts:266–282,380–383. Общая очистка в specs/evidence/rust-m0r2-plugin-success/domain-v232/runtime36/result.json. Перечни specs/evidence/rust-m5/6-01{1,2}/manifest.json.gz.

## Tasks & Acceptance

Implementer проверяет только активный ID по заданию из context. Для каждого ID подготовить пару заданий specs/rust-m5-model-context-dNN-*.md. Только tester пишет указанные файлы и соседние dNN*.ts. Координатор сохраняет отдельный акт и коммит после проверок и ревью.
- [x] M5.09.r.model.list.transform-order — rust/e2e/tests/model-context/test_d49.py — проверить значения и порядок Promise
- [x] M5.09.r.model.list.error — rust/e2e/tests/model-context/test_d50.py — проверить ошибку Promise и очистку
- [x] M5.10.r.model.list.scope — rust/e2e/tests/model-context/test_d51.py — проверить результат и закрытие Effect
- [x] M5.10.r.model.list.finalizer — rust/e2e/tests/model-context/test_d52.py — проверить ошибку и прерывание Effect
- [x] M5.09.r.model.reload.transform-order — rust/e2e/tests/model-context/test_d53.py — проверить значения и порядок Promise
- [x] M5.09.r.model.reload.error — rust/e2e/tests/model-context/test_d54.py — проверить ошибку Promise и очистку
- [x] M5.10.r.model.reload.scope — rust/e2e/tests/model-context/test_d55.py — проверить результат и закрытие Effect
- [x] M5.10.r.model.reload.finalizer — rust/e2e/tests/model-context/test_d56.py — проверить ошибку и прерывание Effect
- [x] M5.09.r.model.default.transform-order — rust/e2e/tests/model-context/test_d57.py — проверить значения и порядок Promise
- [x] M5.09.r.model.default.error — rust/e2e/tests/model-context/test_d58.py — проверить ошибку Promise и очистку
- [x] M5.10.r.model.default.scope — rust/e2e/tests/model-context/test_d59.py — проверить результат и закрытие Effect
- [x] M5.10.r.model.default.finalizer — rust/e2e/tests/model-context/test_d60.py — проверить ошибку и прерывание Effect

- Given зарегистрированный плагин, when CLI вызывает RPC, then каждое значение и порядок соответствуют матрице.
- Given сбой или прерывание области, when CLI завершает экземпляр, then причина сохранена, каждый финализатор владельца выполнен однократно, EOF и код 0.

## Spec Change Log
D49 v1.2. Расхождение в пакетах продукта требует точечного переноса model.list. Сохраняется неизменённый клиент регрессии. Клиент кандидата генерируется автоматически по AGENTS.md.

## Review Triage Log

### 2026-12-29 — Review pass

- verdicts: 15 findings — high 0, medium 5, low 6, false 4, maybe-false 0
- findings:
  - [medium] [patch] Проверка корня rust-foundation не проверяет epic-six. Отдельный запуск в продукте выявил пять ошибок линтера. Все пять нарушений устранены в попытке 12, повторная проверка в попытке 13 прошла.
  - [false] [reject] У регрессий был внешний env -i с HOME и PATH. Вложенный скрипт получает очищенное окружение.
  - [low] [patch] В архиве сохранены команды без имён отдельных временных файлов. Для повторного запуска нужен именованный перечень, см. результат ниже.
  - [false] [reject] Параметр types воспроизводит существующий публичный контракт закреплённого Original 2.3.2, группа уже помечена Experimental.
  - [low] [patch] В описании API уточнены порядок групп, повторы и приоритет бесплатных моделей.
  - [medium] [patch] Добавлен HTTP-сценарий обоих клиентов на локальном сервере, прошёл.
  - [low] [reject] get, all и small соответствуют эталону. Отдельные тесты этих методов выходят за заданный набор операций D6.
  - [medium] [patch] Добавлены варианты тарифов. Вызов costs завершился ошибкой. В попытке 13 повтор после исправления фикстуры прошёл.
  - [false] [reject] В generated Effect используется ClientApi из Protocol, который ссылается на тот же Config.Entry. Отдельного сгенерированного предиката ProxyUrl нет.
  - [low] [defer] Отдельно проверить поля, доступные только моделям, при декодировании provider. Наследование и приоритет false уже проверяет D51. Окончательная оценка осталась до следующего цикла.
  - [low] [reject] Матрица описывает пустой выбор. Различия сериализации описаны в D57 и D59. Для Promise это null, для Effect undefined.
  - [low] [patch] Повторное замечание о приоритете бесплатных моделей закрыто описанием API.
  - [medium] [patch] Отдельная проверка HTTP из аудита намерения добавлена. Ответы Promise не проходят валидацию схемой Effect.
  - [medium] [patch] Пробел в проверках HTTP-параметров закрыт 26 утверждениями.
  - [false] [reject] Аудит намерения зафиксировал промежуточный объём. Следующие мини-эпики не запускались по условию о последовательной приёмке.

## Verification

Из rust/e2e выполнить python3 -m unittest discover -s tests/model-context с драйвером agent-context. Проверить типы, cargo fmt, check, clippy, build, test, M1c, плагины, клиент, TUI и bun run check. Все обязательные проверки должны пройти.

## Auto Run Result

### Первая остановка

Статус на момент остановки — blocked. Принято 0 из 12. Остановка на M5.09.r.model.list.transform-order. Использовано 4 из 14 попыток, активной нет. [Акт воспроизведения](../../../../../specs/evidence/rust-m5/6-011.model.list.transform-order/attempt-04.json) и [лог](../../../../../specs/evidence/rust-m5/6-011.model.list.transform-order/attempt-04-baseline.log).

1. Подготовка выявила отличие SDK продукта от эталона в обработке типов и бесплатных моделей.
2. Мост с SDK из rust-foundation не прошёл проверку типов, 28 ошибок. Корневой SDK не содержит расширений моста.
3. В epic-six подготовлены изменения Schema, Core, Protocol, Server и две тестовые фикстуры. Обязательная команда bun run generate в packages/client завершилась с кодом 1.
4. На исходных пакетах продуктовой ревизии 2854f24c9d1a54ce1ea6f6a6bc57eed7d78cc06f вне изменённого дерева получена та же ошибка Unportable schema: config.config.get.success.

Генератор обходит весь API. В packages/schema/src/config/notification.ts проверка ProxyUrl через Schema.makeFilter не имеет переносимого описания, требуемого packages/httpapi-codegen/src/index.ts. Для разблокировки нужно отдельно обеспечить переносимость схемы уведомлений с сохранением правил URL. Клиент вручную не менялся. Незавершённые правки оставлены в рабочих деревьях. git diff --check прошёл для отслеживаемых изменений продукта. Тесты CLI, полные регрессии и приёмочное ревью не проводились. Коммитов и отправки нет. Следующие строки и мини-эпики не запускались.

### Возобновление

По поручению пользователя устранена блокировка ProxyUrl. История попыток сохранена. Импорт внешнего фильтра в попытке 5 не поддерживался генератором типов Promise. В попытке 6 встроена самодостаточная проверка без изменения правил URL. Два запуска генерации дали одинаковый результат, 14 тестов схемы и 96 генератора прошли. Прямой вызов bun check в попытках 6 и 7 дал ошибки типов Node в клиенте и Drizzle в мосте. Штатные команды bun run typecheck в клиенте, схеме и мосте завершились успешно. В D50 отсчёт повторных вызовов начинается с первого RPC после завершения активации. D51 добавила наследование настроек совместимости, сохранив отдельные поля модели.

### Акты E6-D6

- [D49 · M5.09.r.model.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.model.list.transform-order/attempt-08.json) · 8/14 · `374da7ad0fd7899c1834d0981ff4473ff0bdb960` · Проверены полный ответ Promise model.list, фильтры, приоритет бесплатных моделей, порядок ABC, снятие B и очистка. Исправлена генерация клиента для ProxyUrl без ослабления проверки URL.
- [D50 · M5.09.r.model.list.error](../../../../../specs/evidence/rust-m5/6-011.model.list.error/attempt-03.json) · 3/14 · `eb3246e7270a68b3ef2dc986265666ef8153ce8d` · Проверены SchemaError для неверного элемента и null, пути, повторные чтения, отсутствие повторной обработки и очистка.
- [D51 · M5.10.r.model.list.scope](../../../../../specs/evidence/rust-m5/6-012.model.list.scope/attempt-01.json) · 1/14 · `10052062e360b90e5431a8f55b20463133486432` · Проверены полный ответ Effect model.list, наследование compatibility, приоритет false, порядок ABC, завершение AC и восстановление.
- [D52 · M5.10.r.model.list.finalizer](../../../../../specs/evidence/rust-m5/6-012.model.list.finalizer/attempt-01.json) · 1/14 · `1fe2435d87c03bdc7316bda69b6b1c9cda3d3ab3` · Подтверждены завершение области с исходной ошибкой, прерывание, AC и однократная очистка.
- [D53 · M5.09.r.model.reload.transform-order](../../../../../specs/evidence/rust-m5/6-011.model.reload.transform-order/attempt-01.json) · 1/14 · `f5c7ed074ea89fb0a1ceadef847aa347e9b41d45` · Проверены обновление A1→A2 после reload, повтор от исходной модели, порядок ABC, AC, A и восстановление.
- [D54 · M5.09.r.model.reload.error](../../../../../specs/evidence/rust-m5/6-011.model.reload.error/attempt-01.json) · 1/14 · `321ee5df22bee6eea68171707a445108274280e3` · Сбойный плагин отключён после частичного изменения, здоровые результаты и RPC сохранены при двух reload.
- [D55 · M5.10.r.model.reload.scope](../../../../../specs/evidence/rust-m5/6-012.model.reload.scope/attempt-01.json) · 1/14 · `842fd663edf14274a1fdd248a2011337d39aba5d` · Подтверждены смена настройки, два reload ABC, автоматическое снятие B, AC, повторный dispose и восстановление.
- [D56 · M5.10.r.model.reload.finalizer](../../../../../specs/evidence/rust-m5/6-012.model.reload.finalizer/attempt-01.json) · 1/14 · `366121bff1e54c50cf0973750ffaceecf6a0e318` · Проверены прерывание, ошибка области и отключение сбойного обработчика с сохранением здорового.
- [D57 · M5.09.r.model.default.transform-order](../../../../../specs/evidence/rust-m5/6-011.model.default.transform-order/attempt-02.json) · 2/14 · `7766344f9a23e9c6059df6a6fc6e14e99568c2ba` · Подтверждены явный выбор, запасной выбор по текстовым возможностям, пустой ответ, приоритеты, порядок и очистка.
- [D58 · M5.09.r.model.default.error](../../../../../specs/evidence/rust-m5/6-011.model.default.error/attempt-01.json) · 1/14 · `85412f59590c360ba16ad41dc02bb95e229f6fac` · Оба некорректных location отклонены с точными путями до и после опустошения каталога. Выбор восстановлен.
- [D59 · M5.10.r.model.default.scope](../../../../../specs/evidence/rust-m5/6-012.model.default.scope/attempt-01.json) · 1/14 · `4a16d6577de5ed8eff091588b1db1f9d03e08120` · Проверены 13 случаев, data undefined, наследование, ABC и восстановление AC при завершении области.
- [D60 · M5.10.r.model.default.finalizer](../../../../../specs/evidence/rust-m5/6-012.model.default.finalizer/attempt-01.json) · 1/14 · `d2db943f0dcd3b528a772787a47cf794999d01b4` · Проверены оба завершения области и восстановление выбора. Все 74 теста model-context пройдены.


### Остановка после итогового ревью

Статус blocked. Из 12 строк E6-D6 11 сохраняют первичную приёмку. D49 повторно открыта, использовано 11 из 14 попыток, активной нет. Коммиты epic-six до d2db943f0dcd3b528a772787a47cf794999d01b4 сохранены. До исправлений по общему ревью прошли 74 теста model-context, Cargo 273 с 11 ignored, M1c 21, плагины 2, клиент 5, TUI 4, проверки типов и 35 кэшированных задач корня rust-foundation. [Архив](../../../../../specs/evidence/rust-m5/e6-d6-logs.tar.gz) и [команды](../../../../../specs/evidence/rust-m5/e6-d6-checks.json) относятся к этому состоянию. Команды в порядке массива соответствуют /tmp/d6env, d6suite, d6cargo, d6reg, d6isol, d6regisol, d6ts, d6row.

В попытке 9 повторная генерация клиента и HTTP-тест прошли, а costs вернул CALL_FAILED. В попытке 10 прервалась среда, результат проверки сервера не сохранился. В попытке 11 проверка типов сервера и HTTP-тест прошли. В тестовый каталог тарифов добавлен фиктивный ключ, чтобы модели с положительной ценой входа были доступны. Повторный запуск costs не состоялся.

[Проверка epic-six](../../../../../specs/evidence/rust-m5/6-011.model.list.transform-order/product-check11.log) завершилась с кодом 1 до typecheck. Правило no-restricted-globals запрещает Reflect.get в неизменённых rust/bridge-host/sdk.ts:738 и provider-error.ts:6,8 и Reflect.apply в новых rust/e2e/tests/model-context/d50.ts:68 и d58.ts:67. Для продолжения нужно исправить обращения к Reflect в мосте и тестах, восстановить CLI, проверить costs и повторить приёмку. Подготовленные изменения итогового ревью не закоммичены. E6-D7–D10 не запускались. Отправки в origin не было.


### Итог повторной проверки

[D49 · M5.09.r.model.list.transform-order](../../../../../specs/evidence/rust-m5/6-011.model.list.transform-order/attempt-13.json) принята на попытке 13/14. Коммит `bfe8200bfb458f62720ed6c75ee4a191fa093162` завершает E6-D6. Все 12 строк приняты, активных попыток нет. Осталось по одной попытке D49, 11 у D50, 12 у D57 и по 13 у остальных. Всего использовано 27 попыток.

В rust/bridge-host/provider-error.ts и sdk.ts добавлены проверки наличия полей перед чтением. В d50.ts и d58.ts невалидные данные передаются прямыми вызовами. В d49.ts и test_d49.py проверяются три тарифа, в packages/server/tests/model-list.test.ts шесть запросов каждого клиента, в packages/protocol/src/groups/model.ts уточнено описание сортировки. Изменения правил линтера отсутствуют. В попытке 12 линтер прошёл, а проверка типов выявила ошибку диагностического резюме тарифов. В попытке 13 исправлено только его объявление. Уточнения проверены независимым ревью без новых замечаний.

В epic-six bun run check дал 0 ошибок и предупреждений, 35 из 35 задач без кэша, повторно 35 из кэша. Восстановленная сборка CLI совпала с принятой побайтно по SHA-256. Типы моста и трёх плагинов проверены. Пройдены costs, сценарий отказа провайдера, 74 model-context, 21 M1c, 2 проверки плагинов, 5 клиента и 4 TUI. HTTP-тест с 26 утверждениями и типы сервера прошли в попытке 11. [Подробные результаты и команды](../../../../../specs/evidence/rust-m5/e6-d6-review-logs.tar.gz).

Из замечаний итогового ревью исправлены четыре группы medium и две low, включая пробел HTTP и повторяющиеся замечания о сортировке. Сохранено одно отложенное замечание о проверке двух полей совместимости. Дополнительное ревью рекомендуется для этой границы. Причины отклонения остальных замечаний приведены в Review Triage Log. Обе ветки перед отправкой требуют завершения следующих мини-эпиков по запросу.
