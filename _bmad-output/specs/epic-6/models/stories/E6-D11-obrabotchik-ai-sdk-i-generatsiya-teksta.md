---
title: 'Обработчик AI SDK и генерация текста'
type: chore
created: '2026-12-29'
status: done
baseline_revision: 7677ad425cb3157b7dae946ccc9d2d59b72ae8d7
review_loop_iteration: 0
followup_review_recommended: true
product_baseline: f3c9b0c0e462fbcc438289a726d161f8c18bff3b
context: ['specs/rust-m5-model-context-d97-implementation-v1.0.md']
warnings: [multiple-goals, oversized]
deferred: []
---

<intent-contract>

## Intent

До этого запуска совместимость методов раздела E6-D11 с Original не подтверждена отдельно. Проверить хуки AI SDK и генерацию в неизменённых Promise и Effect плагинах через публичный Rust CLI.

## Boundaries & Constraints

Только строки E6-D11 по порядку, одна активная попытка, максимум 14 на ID. Linux ARM64, изоляция M4, без внешней сети и реальных секретов. Сохранить неизменённые плагины и клиент. Не менять Original.

## I/O & Edge-Case Matrix

| Метод | Вход | Результат | Крайний случай |
|---|---|---|---|
| aisdk.hook | sdk, language, providerID | последовательная передача изменений и правильный текст | другой провайдер пропускается, ошибка B прерывает цепочку |
| generate.text | prompt, явная или стандартная модель | объект с текстом | неизвестная модель даёт Generate.ModelNotFoundError |

</intent-contract>

## Code Map

- В epic-six проверять rust/bridge-host/sdk.ts:306–340, packages/core/src/aisdk.ts:263–348, generate.ts:37–81 и plugin/host.ts. Исправлять только доказанные расхождения по текущему заданию. Публичные тесты в rust/e2e/tests/model-context, примеры D49–60, driver в tests/agent-context.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/aisdk.ts:285–377, generate.ts:133–174, plugin/host.ts:157–194,321–323. Общие наблюдения specs/evidence/rust-m0r2-plugin-success/current-public-v232 и HE-HOOK-ORDER-01 в rust-m0r3-plugin-rejections. Сверить ID с specs/evidence/rust-m5/6-011 и 6-012.

## Tasks & Acceptance

Implementer работает только с активным ID по заданию из context. Последующие строки выдаёт координатор по одной с отдельными заданиями specs/rust-m5-model-context-dNN-*.md. Tester владеет файлами ниже и соседними dNN*.ts. Координатор проверяет CLI, регрессии, ревью и сохраняет отдельные акты и коммиты.

- [x] M5.09.r.aisdk.hook.transform-order — rust/e2e/tests/model-context/test_d97.py — проверить порядок Promise
- [x] M5.09.r.aisdk.hook.error — rust/e2e/tests/model-context/test_d98.py — проверить ошибку Promise
- [x] M5.10.r.aisdk.hook.scope — rust/e2e/tests/model-context/test_d99.py — проверить область Effect
- [x] M5.10.r.aisdk.hook.finalizer — rust/e2e/tests/model-context/test_d100.py — проверить финализацию Effect
- [x] M5.09.r.generate.text.transform-order — rust/e2e/tests/model-context/test_d101.py — проверить порядок Promise
- [x] M5.09.r.generate.text.error — rust/e2e/tests/model-context/test_d102.py — проверить ошибку Promise
- [x] M5.10.r.generate.text.scope — rust/e2e/tests/model-context/test_d103.py — проверить область Effect
- [x] M5.10.r.generate.text.finalizer — rust/e2e/tests/model-context/test_d104.py — проверить финализацию Effect

- Given регистрации A, B и C, when CLI вызывает RPC генерации с новой конфигурацией, then полные значения и порядок совпадают с матрицей, снятие B оставляет AC.
- Given ошибка hook или выбора модели, when запрос отклонён, then тип и поля совпадают с заданием и следующий исправный запрос успешен.
- Given вложенная область B, when она завершается успешно, ошибкой или прерыванием, then оставшиеся регистрации работают, причина сохраняется и финализаторы вызываются однократно до EOF.

## Spec Change Log

## Review Triage Log

### 2026-12-29 — Review pass
- verdicts: 14 findings — high 0, medium 6, low 3, false 5, maybe-false 0
- findings:
  - `[false]` `[reject]` Совпадение chat после неудачного разрешения. В неизменном каталоге resolve находит chat. При изменении между чтениями Original generate.ts:173–190 также включает chat, исключение изменило бы контракт.
  - `[false]` `[reject]` Повторное чтение после отказа присутствует в том же порядке у Original. Сохранение старого снимка расходилось бы с эталоном.
  - `[false]` `[reject]` Неперечисляемая cause видна при прямом чтении внутренней ошибки. В handlers/generate.ts:24 создаётся отдельная HTTP-ошибка только с сообщением, а в plugin/host.ts хук получает отдельную InvalidRequestError. Передачи cause через эти интерфейсы нет.
  - `[medium]` `[patch]` При доступной q/m проверено отсутствие p/m.
  - `[low]` `[patch]` Проверены точные сообщения для несовместимых video и decision.
  - `[medium]` `[patch]` Отдельное наблюдение language подтверждает отсутствие входа при отказе sdk.
  - `[medium]` `[patch]` Журнал локальной модели D98 не пополняется при отказах и показывает единственный запрос при восстановлении.
  - `[medium]` `[patch]` В D101 изменение modelID наблюдается через реальные аргументы SDK.
  - `[medium]` `[patch]` В D103/D104 журнал генерации подтверждает возврат исходного modelID при закрытии области.
  - `[low]` `[patch]` Инструкция разделяет полную проверку на итоговой ревизии и сверку деревьев отдельных попыток.
  - `[medium]` `[patch]` Коллизия ID у разных провайдеров проверена в D102. Общая причина с четвёртой строкой.
  - `[false]` `[reject]` Появление chat между чтениями даёт ту же классификацию в Original и продукте. Изменять её отдельно в продукте нельзя без потери совместимости.
  - `[low]` `[patch]` Для воспроизведения отдельной попытки явно указан product_revision. Общая причина с десятой строкой.
  - `[false]` `[reject]` По манифесту generate.text не возвращает регистрацию. D104 проверяет финализацию области после успешного запроса. Прерывание активного транспорта этим сценарием не установлено и в критерии строки не заявлено.


## Verification

Из rust/e2e запускать python3 -m unittest discover -s tests/model-context -p 'test_dNN.py' -v для каждой строки со своим номером, с PYTHONPATH=tests/agent-context. В конце проверить все тесты текущего раздела. Проверить типы фикстур и bun run check. При неизменных пакетах, мосте и CLI сверить хеши и использовать успешные регрессии D49 из попытки 13. При изменениях повторить затронутые проверки. Все обязательные проверки должны пройти.

### Акты E6-D11

- [D97 · M5.09.r.aisdk.hook.transform-order](../../../../../specs/evidence/rust-m5/6-011.aisdk.hook.transform-order/attempt-01.json) · 1/14 · `8d10f2e982b6e4555f20d01faad16c62f35eae3a` · Подтверждены фильтр, параметры, передача sdk и language, асинхронный порядок ABC → AC и снятие всех регистраций.
- [D98 · M5.09.r.aisdk.hook.error](../../../../../specs/evidence/rust-m5/6-011.aisdk.hook.error/attempt-02.json) · 2/14 · `aa16a3de0f33c479a340f3262014830dd6718c3a` · Проверены AB без C для sdk и language, точная ошибка и восстановление AC. Core 43, HTTP 1, плагины 2, клиент 5, check 35/35.
- [D99 · M5.10.r.aisdk.hook.scope](../../../../../specs/evidence/rust-m5/6-012.aisdk.hook.scope/attempt-02.json) · 2/14 · `223970c39e977dd94c886b5db5860d5d72938ebb` · Проверены оба события, ABC → AC при закрытии области B, явное снятие, маркеры и EOF.
- [D100 · M5.10.r.aisdk.hook.finalizer](../../../../../specs/evidence/rust-m5/6-012.aisdk.hook.finalizer/attempt-01.json) · 1/14 · `1a5fcf451059f525c49203c21b2c8757a30fe19a` · Два процесса подтвердили причину завершения, снятие B и AC при живом владельце, однократное закрытие.
- [D101 · M5.09.r.generate.text.transform-order](../../../../../specs/evidence/rust-m5/6-011.generate.text.transform-order/attempt-01.json) · 1/14 · `d80eb9e0723d6e63b5d65d2a0814e35f3cca2b81` · Сверены фактические модели и запросы, последовательность ответов и завершение владельца.
- [D102 · M5.09.r.generate.text.error](../../../../../specs/evidence/rust-m5/6-011.generate.text.error/attempt-01.json) · 1/14 · `fc3fd01a0d4702929a0875f6df07b3431a049f9f` · Сверены ModelNotFoundError и UnsupportedModelError, отсутствие вызовов при отказе и успех после каждого отказа. Core 43, HTTP 1, плагины 2, клиент 5, check 35/35.
- [D103 · M5.10.r.generate.text.scope](../../../../../specs/evidence/rust-m5/6-012.generate.text.scope/attempt-01.json) · 1/14 · `539ebc436e93506e5edf0d37a88cb00794034af7` · Проверены запросы, ответы, восстановление каталога после закрытия области и однократное завершение.
- [D104 · M5.10.r.generate.text.finalizer](../../../../../specs/evidence/rust-m5/6-012.generate.text.finalizer/attempt-01.json) · 1/14 · `598eea4d31a3c4473845114c8a43f8933dadddf8` · Два процесса подтвердили причину закрытия и повторный успех. Прошли все 10 сценариев и check 35/35.

### Повторная приёмка

- [D98 · M5.09.r.aisdk.hook.error](../../../../../specs/evidence/rust-m5/6-011.aisdk.hook.error/attempt-03.json) · 3/14 · `a6854c892b5ac7a4c92027363c83f01133fbf556` · Нет вызовов модели при отказе B и language при сбое sdk. После снятия B ровно один запрос.
- [D101 · M5.09.r.generate.text.transform-order](../../../../../specs/evidence/rust-m5/6-011.generate.text.transform-order/attempt-02.json) · 2/14 · `ff767229cd31a1200c632df030c3d8f6be2fe769` · При неизменном id m SDK получил mapped, затем исходный m после снятия преобразования.
- [D102 · M5.09.r.generate.text.error](../../../../../specs/evidence/rust-m5/6-011.generate.text.error/attempt-02.json) · 2/14 · `1c8c4f784f4e2473498b206425f27aaa7e32d6fc` · Проверены q/m при отсутствующей p/m, несовместимые image, video и decision, отсутствие вызовов при отказах и успех после каждого.
- [D103 · M5.10.r.generate.text.scope](../../../../../specs/evidence/rust-m5/6-012.generate.text.scope/attempt-02.json) · 2/14 · `547be0f4c4cf6f68c457d58362c98843f99f3e62` · Подтверждена смена modelID в SDK и восстановление до явного снятия регистрации.
- [D104 · M5.10.r.generate.text.finalizer](../../../../../specs/evidence/rust-m5/6-012.generate.text.finalizer/attempt-02.json) · 2/14 · `e085fd120306c9ad237f0447cbe1d98013ff3334` · После ошибки и прерывания SDK снова получает m до явного снятия. Повторно прошли все 10 сценариев и check.

## Auto Run Result

Приняты все 8 строк E6-D11. В epic-six исправлена классификация ошибок генерации для плагинов в packages/core/src/generate.ts и packages/core/src/plugin/host.ts. Добавлены публичные тесты и плагины в rust/e2e/tests/model-context, итоговая ревизия `e085fd120306c9ad237f0447cbe1d98013ff3334`. Акты перечислены выше. В rust-foundation обновлены задания, журнал и спецификация эпика, счётчик попыток и родительские статусы.

Проверки типов плагинов и 10 сценариев CLI раздела прошли. В конце каждого изолированного прогона остался только ps. В epic-six прошёл bun run check, 35 задач. CLI и мост совпадают по хешам с D49. На обеих версиях изменённых пакетов прошли 43 проверки Core, одна HTTP, две проверки плагинов и пять клиента. [Проверки](../../../../../specs/evidence/rust-m5/e6-d11-checks.json) и [журналы](../../../../../specs/evidence/rust-m5/e6-d11-logs.tar.gz).

Использовано 15 попыток. Остатки из 14 по ID: D97 — 13, D98 — 11, D99 — 12, D100 — 13, D101 — 12, D102 — 12, D103 — 12, D104 — 12. Активных попыток нет.

По итогам ревью исправлены 5 групп средней важности и 2 низкой, отложенных нет. Причины 5 отклонений приведены в Review Triage Log. Повторно проверены все пять изменённых строк. Рекомендуется отдельное ревью прерывания уже выполняющегося запроса. Здесь проверено прерывание области после успешного ответа. Гонка изменения каталога между чтениями не воспроизводилась, сохранено поведение Original по исходникам.
