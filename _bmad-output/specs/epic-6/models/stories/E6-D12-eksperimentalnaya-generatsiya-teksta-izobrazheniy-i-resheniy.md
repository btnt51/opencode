---
title: 'Экспериментальная генерация текста, изображений и решений'
type: chore
created: '2026-12-29'
status: done
baseline_revision: c96030fef129626a17d3e82ba6bead52284aeadf
review_loop_iteration: 0
followup_review_recommended: true
product_baseline: e085fd120306c9ad237f0447cbe1d98013ff3334
context: ['specs/rust-m5-model-context-d105-implementation-v1.1.md']
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

До этого запуска совместимость методов раздела E6-D12 с Original не подтверждена отдельно. Проверить методы ctx.experimental.generate в неизменённых Promise и Effect плагинах через публичный Rust CLI.

## Boundaries & Constraints

Только строки E6-D12 по порядку, одна активная попытка, максимум 14 на ID. Linux ARM64, изоляция M4, без внешней сети и реальных секретов. Сохранить неизменённые плагины и клиент. Не менять Original.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| text | prompt, model? | text, явная или стандартная модель | неизвестная и несовместимая модели |
| image | model, prompt, images, n, aspect, resolution | изображения с data, mime и метаданными | ошибка выбора, восстановление |
| decisions | model, input, questions | ответы в порядке вопросов, метаданные | дубликат имени или несовместимая модель |

</intent-contract>

## Code Map

- В epic-six проверять rust/bridge-host/sdk.ts:306–340, packages/core/src/aisdk.ts:263–348, generate.ts:37–81 и plugin/host.ts. Исправлять только доказанные расхождения по текущему заданию. Публичные тесты в rust/e2e/tests/model-context, примеры D101–104, driver в tests/agent-context.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/aisdk.ts:285–377, generate.ts:133–263, packages/schema/src/generate.ts, plugin/host.ts:157–194,321–323. Общие наблюдения specs/evidence/rust-m0r2-plugin-success/current-public-v232 и server-forwarding-v232 runtime46. Сверить ID с specs/evidence/rust-m5/6-011 и 6-012.

## Tasks & Acceptance

Implementer работает только с активным ID по заданию из context. Последующие строки выдаёт координатор по одной с отдельными заданиями specs/rust-m5-model-context-dNN-*.md. Tester владеет файлами ниже и соседними dNN*.ts. Координатор проверяет CLI, регрессии, ревью и сохраняет отдельные акты и коммиты.

- [x] M5.09.r.experimental.generate.text.transform-order — rust/e2e/tests/model-context/test_d105.py — проверить порядок Promise
- [x] M5.09.r.experimental.generate.text.error — rust/e2e/tests/model-context/test_d106.py — проверить ошибку Promise
- [x] M5.10.r.experimental.generate.text.scope — rust/e2e/tests/model-context/test_d107.py — проверить область Effect
- [x] M5.10.r.experimental.generate.text.finalizer — rust/e2e/tests/model-context/test_d108.py — проверить финализацию Effect
- [x] M5.09.r.experimental.generate.image.transform-order — rust/e2e/tests/model-context/test_d109.py — проверить порядок Promise
- [x] M5.09.r.experimental.generate.image.error — rust/e2e/tests/model-context/test_d110.py — проверить ошибку Promise
- [x] M5.10.r.experimental.generate.image.scope — rust/e2e/tests/model-context/test_d111.py — проверить область Effect
- [x] M5.10.r.experimental.generate.image.finalizer — rust/e2e/tests/model-context/test_d112.py — проверить финализацию Effect
- [x] M5.09.r.experimental.generate.decisions.transform-order — rust/e2e/tests/model-context/test_d113.py — проверить порядок Promise
- [x] M5.09.r.experimental.generate.decisions.error — rust/e2e/tests/model-context/test_d114.py — проверить ошибку Promise
- [x] M5.10.r.experimental.generate.decisions.scope — rust/e2e/tests/model-context/test_d115.py — проверить область Effect
- [x] M5.10.r.experimental.generate.decisions.finalizer — rust/e2e/tests/model-context/test_d116.py — проверить финализацию Effect

- Given явная модель, when плагин вызывает генерацию, then запрос и упорядоченный результат совпадают с матрицей и заданием строки.
- Given неверная модель, when запрос отклонён, then тип и поля ошибки совпадают, после отказа возможен успех.
- Given вложенная область Effect, when она завершается успешно, ошибкой или прерыванием, then владелец остаётся активным, закрытие однократно до EOF.

## Spec Change Log

D105. После попытки 1 пользователь разрешил tester изменение packages/core/test/plugin/host.ts для E6-D12. Попытка 2 продолжает исходный бюджет.

## Review Triage Log

### 2027-01-01 — Review pass
- verdicts: 20 findings — high 1, medium 12, low 3, false 4, maybe-false 0
- findings:
  - `[medium]` `[patch]` Нечисловые ключи score могли вызвать исключение при построении ответа. D114 отклоняет их типизированной ошибкой до создания результата.
  - `[medium]` `[patch]` В assets номера ссылок выбираются с учётом уже занятых в тексте, JSON и вопросах.
  - `[low]` `[patch]` Построение state в assets заменено линейным проходом без копирования накопленного массива на каждом шаге.
  - `[medium]` `[patch]` Для формата audio используются только собственные ключи таблицы. Проверены constructor и x-wav.
  - `[low]` `[patch]` В тестах зафиксирован приоритет provider_metadata.openrouter над native, при этом верхнеуровневая стоимость и токены берутся из исходного usage согласно Original.
  - `[false]` `[reject]` Original decision-client.ts проверяет диапазон, тип и множество вариантов. Он не требует нормализации суммы и пересчёта оценки. Требование суммы 1 меняло бы приём ответов. Добавлена проверка сохранения исходных вероятностей.
  - `[low]` `[patch]` Для нестандартного разрешения проверено значение 1k по правилу Original xai-images.ts и image-sizing.ts.
  - `[false]` `[reject]` Обе схемы Original допускают 0:1. Зафиксирована точная передача этого значения, отказ до HTTP изменил бы контракт.
  - `[false]` `[reject]` Приоритет x-should-retry над категорией ошибки точно определён в Original model-retry.ts:110–121. Его изменение нарушило бы совместимость. Заголовок true разрешает повтор независимо от типа сбоя.
  - `[medium]` `[patch]` D110 проверяет исчерпание трёх повторов и Retry-After. Независимость счётчиков смешанных отказов сверена по исходникам, без изменения системного времени.
  - `[medium]` `[patch]` D114 проверяет правильные имена с неверными значениями, типами и уровнями и восстановление после каждого отказа.
  - `[medium]` `[patch]` Для постоянной 503 проверены четыре POST и поля последней ошибки. Общая причина с замечанием о покрытии повторов.
  - `[medium]` `[patch]` При полном наборе имён проверена ошибка DecisionClient отдельно от ошибки System One. Общая причина с замечанием о неверных значениях.
  - `[false]` `[reject]` Раздел проверяет API плагина и закрытие окружающей области. Прерывание активной генерации и самостоятельные команды CLI в строках не заявлены.
  - `[medium]` `[patch]` Ошибка недоступного варианта текста передаётся как Generate.InvalidRequestError с полем model.variant.
  - `[medium]` `[patch]` Запросы текста плагинов используют единый идентификатор при повторе и сохраняют статус и причину отказа. Проверены 401 и обе ветки 503.
  - `[medium]` `[patch]` Некорректный индекс score исключён до конструирования ответа. Общая причина с первым замечанием.
  - `[medium]` `[patch]` Дробные миллисекунды Retry-After округляются вверх с проверкой допустимого диапазона.
  - `[medium]` `[patch]` В режиме assets проверены две PNG рядом с занятыми ссылками в трёх видах входных данных. Общая причина со вторым замечанием.
  - `[high]` `[patch]` Настройки accessToken и authToken исключены из JSON двух новых провайдеров. Проверено на синтетических значениях вместе с сохранением авторизации и обычных параметров.


## Verification

Из rust/e2e запускать python3 -m unittest discover -s tests/model-context -p 'test_dNN.py' -v для каждой строки со своим номером, с PYTHONPATH=tests/agent-context. В конце проверить все тесты текущего раздела. Проверить типы фикстур и bun run check. При неизменных пакетах, мосте и CLI сверить хеши и использовать успешные регрессии D49 из попытки 13. При изменениях повторить затронутые проверки. Все обязательные проверки должны пройти.

### Акты E6-D12

- [D105 · M5.09.r.experimental.generate.text.transform-order](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.text.transform-order/attempt-02.json) · 2/14 · `4678650bc9827cd14bc72da327bedb139cc43bda` · Добавлен experimental.generate.text с сохранением generate.text и terminal.read. Проверены mapped, default, восстановление, Core 43, HTTP 1, плагины 2, клиент 5, check 35/35 без кеша.
- [D106 · M5.09.r.experimental.generate.text.error](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.text.error/attempt-01.json) · 1/14 · `10776c6469870532bed42707114e886c202a2b58` · Проверены точные ошибки четырёх ссылок, отсутствие вызовов модели при отказе и успех после каждого.
- [D107 · M5.10.r.experimental.generate.text.scope](../../../../../specs/evidence/rust-m5/6-012.experimental.generate.text.scope/attempt-01.json) · 1/14 · `8f18818566b8790de1ba3d88ac1c7f7f498911a1` · Подтверждены смена modelID и возврат к m при закрытии области, стандартная модель и маркеры.
- [D108 · M5.10.r.experimental.generate.text.finalizer](../../../../../specs/evidence/rust-m5/6-012.experimental.generate.text.finalizer/attempt-01.json) · 1/14 · `8863e0b6816ace8fffd5e5d7ed260f6725c903c6` · В отдельных процессах проверены ошибка и прерывание, восстановление и однократное закрытие.
- [D109 · M5.09.r.experimental.generate.image.transform-order](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.image.transform-order/attempt-02.json) · 2/14 · `3df5640c6bf3b82e9514b318f8cf3577fc968e8b` · Сверены два запроса xAI через loopback, порядок PNG и метаданные. Нативный протокол сохранён. AI 26, Core 43, HTTP 1, check 35/35, плагины 2, клиент 5.
- [D110 · M5.09.r.experimental.generate.image.error](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.image.error/attempt-02.json) · 2/14 · `6188aae6347808f94f3711fab47cedd44dd097c7` · Проверены 10 отказов с восстановлением, повтор 503 и запрет повтора, 77 регрессий, check 35/35. Смешанные сбои и Retry-After сверены по коду.
- [D111 · M5.10.r.experimental.generate.image.scope](../../../../../specs/evidence/rust-m5/6-012.experimental.generate.image.scope/attempt-01.json) · 1/14 · `f1ff91ea72f9967ddad2bb36f48a789c92f1a2d6` · Подтверждены одиночное поле image, GET и определение MIME PNG, восстановление m и закрытие области.
- [D112 · M5.10.r.experimental.generate.image.finalizer](../../../../../specs/evidence/rust-m5/6-012.experimental.generate.image.finalizer/attempt-01.json) · 1/14 · `a40444fdf0e43b1943eafce8aeea465621ee511f` · Оба процесса подтвердили причину закрытия, возврат к m, повторный успех и однократное завершение.
- [D113 · M5.09.r.experimental.generate.decisions.transform-order](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.decisions.transform-order/attempt-02.json) · 2/14 · `656b662edb79dcbd95afd4347043e873adab64c8` · После прерывания повторно проверены авторизация, порядок, значения, стоимость, токены и отказ по вопросу. 101 регрессия и check 35/35 без кеша.
- [D114 · M5.09.r.experimental.generate.decisions.error](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.decisions.error/attempt-01.json) · 1/14 · `68073c7f1d7dd9c46c61aa14ed5a8ef893c9396b` · Проверены 12 отказов с восстановлением, обе ветки 503, порядок обращений к серверу и финализация.
- [D115 · M5.10.r.experimental.generate.decisions.scope](../../../../../specs/evidence/rust-m5/6-012.experimental.generate.decisions.scope/attempt-01.json) · 1/14 · `6937da2988aba1a6f0bf574260050b3ba891b817` · Проверены три запроса и ответа, возврат к m при завершении области и повторное снятие регистрации.
- [D116 · M5.10.r.experimental.generate.decisions.finalizer](../../../../../specs/evidence/rust-m5/6-012.experimental.generate.decisions.finalizer/attempt-01.json) · 1/14 · `0654b8664fbeeedc10d522f9ce05a033a96d4644` · Оба исхода подтверждены. Повторно прошли 15 сценариев E6-D12 и 10 E6-D11, типы фикстур и check 35/35.

### Повторная приёмка

- [D106 · M5.09.r.experimental.generate.text.error](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.text.error/attempt-03.json) · 3/14 · `0a2aa3705862ff697cfe3734801ebd5dc3bb2a55` · Пять сценариев подтвердили variant, 401, 503 и store для четырёх профилей, один идентификатор при повторе. 101 регрессия и check 35/35.
- [D109 · M5.09.r.experimental.generate.image.transform-order](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.image.transform-order/attempt-03.json) · 3/14 · `83cbf48da07f2cd37a83ab9bbab79ed9dff18086` · Подтверждена фильтрация двух токенов, сохранение seed и авторизации, 0:1 и нестандартное разрешение. 101 регрессия и check 35/35.
- [D110 · M5.09.r.experimental.generate.image.error](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.image.error/attempt-04.json) · 4/14 · `38ed64a37514ac6dfcff757b015a71adc15d8720` · Сверены 4 POST при постоянной 503, минимум Retry-After и округление миллисекунд. Проверки после перезапуска прошли, 101 регрессия и check 35/35.
- [D113 · M5.09.r.experimental.generate.decisions.transform-order](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.decisions.transform-order/attempt-03.json) · 3/14 · `c07991a54c82d3f34a90f0be178de4e07689d08c` · Проверены коллизии ссылок, оба режима передачи медиа, форматы аудио, отсутствие токенов в JSON, метаданные и вероятности. 101 регрессия и check 35/35.
- [D114 · M5.09.r.experimental.generate.decisions.error](../../../../../specs/evidence/rust-m5/6-011.experimental.generate.decisions.error/attempt-03.json) · 3/14 · `7987f14ba70240a22988986e3b37820a85109a19` · Проверены семь дополнительных отказов и восстановление после каждого. Все регрессии и итоговые сценарии двух мини-эпиков прошли.

## Auto Run Result

Приняты 12 задач E6-D12. В epic-six добавлены методы experimental.generate для Promise и Effect, схемы в packages/schema, разрешение моделей и обработка ошибок в packages/core, нативные маршруты xAI Images и OpenRouter System One в packages/ai. Проверки через Rust CLI в rust/e2e/tests/model-context. Ревизия `7987f14ba70240a22988986e3b37820a85109a19`. В rust-foundation обновлены задания, журнал, родительские статусы и акты.

Пройдены типы всех плагинов раздела, 29 сценариев CLI E6-D11 и E6-D12, 35 задач bun run check. На итоговой версии проверены 50 тестов AI, 43 Core, 1 HTTP, 2 проверки плагинов и 5 клиента. [Отчёт](../../../../../specs/evidence/rust-m5/e6-d12-checks.json) и [журналы](../../../../../specs/evidence/rust-m5/e6-d12-logs.tar.gz).

При перезапусках среды утрачена часть первичных временных журналов D105–D112, их акты и хеши сохранены. D110, D113 и D114 после прерываний проверены под следующими номерами. Сборка CLI совпала с принятой по SHA-256. Полный набор обоих разделов повторно проверен на итоговой версии. Внешние провайдеры не вызывались.

Использовано 24 попытки. Остатки из 14 по ID — D105 — 12, D106 — 11, D107 — 13, D108 — 13, D109 — 11, D110 — 10, D111 — 13, D112 — 13, D113 — 11, D114 — 11, D115 — 13, D116 — 13. Активных попыток нет.

Ревью выявило 16 замечаний в 12 группах. Исправлены одна группа высокой важности, восемь средней и три низкой. Отложенных нет. Причины четырёх отклонений приведены в Review Triage Log. Дополнительное ревью рекомендуется при подключении новых провайдеров, поскольку фильтрация полей авторизации проверена на двух маршрутах. Раздельные задержки чередующихся сетевых и серверных ошибок проверены по исходникам, прерывание активного сетевого запроса не измерялось.

По сравнению с закреплённой версией добавлены защиты от передачи токенов в JSON, коллизий ссылок assets, наследуемых ключей формата audio и некорректных индексов score. Основные контракты сверены по исходникам и принятым свидетельствам, обращения к провайдерам проверены на loopback.
