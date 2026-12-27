---
title: Изменение и удаление агента
type: feature
created: '2026-12-27'
status: in-progress
baseline_revision: 'c6e5eeb32b0f0f2b44e1190e00664b271510858d'
product_baseline: 'dab2392c025ea51096597b4c9c457728113408cf'
review_loop_iteration: 0
followup_review_recommended: false
context: [specs/rust-m5-agent-context-a29-implementation-v1.0.md]
warnings: [multiple-goals]
deferred: []
---

<intent-contract>

## Intent

Проверить изменение и удаление агента внутри agent.transform плагинами V2 через Rust CLI bridge. Установить значения, порядок вызовов, откат и очистку для Promise и Effect.

## Boundaries & Constraints

Только восемь строк E6-A4 на Linux ARM64 по порядку. Раздельные бюджеты, задания, проверки, ревью, коммиты и акты. Изоляция M4. Без облака и пользовательских данных. Сохранить неизменённые плагины и клиент. Не начинать E6-A5.

## I/O & Edge-Case Matrix

| Случай | Вход | Результат | Ошибка |
|---|---|---|---|
| update | новый и существующий ID | значения по умолчанию, затем правка с сохранением ключа и позиции | исключение из fn сохраняет объект |
| remove | выбранный, удалённый и неизвестный ID | удаление и выбор build, затем без изменений | отсутствие внутри undefined, снаружи Agent not found с ID |
| Promise | исключение при повторном применении | вклад владельца снят | failed, ссылка и публичное сообщение |
| Effect | выход, ошибка, прерывание | восстановление прежних записей и выбора | по одному маркеру области |

</intent-contract>

## Code Map

- Продукт rust/target/seq-refactor-worktree. В rust/bridge-host/sdk.ts и main.ts проверять адаптеры и закрытие. Править только при доказанном расхождении.
- В rust/e2e/tests/agent-context/ использовать driver.py, finalizer_markers.py и публичные примеры A21–28.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/agent.ts 53–90, state.ts 191–269, plugin.ts 200–253, packages/schema/src/agent.ts 39–52. Значения и обработка ID определены по коду. Общая очистка наблюдалась в specs/evidence/rust-m5/6-012.agent.transform.scope/original-02/result.json. Перечни по [E6-A4](../SPEC.md#e6-a4).

## Tasks & Acceptance

Реализатор проверяет только текущую зарезервированную строку по её заданию. Независимый тестировщик добавляет указанные файлы в rust/e2e/tests/agent-context/. Координатор ведёт проверки и учёт в specs/evidence/rust-m5/ по исходному псевдониму.

- [x] A29 · `M5.09.r.editor.agent.update.transform-order` · test_a29.py и a29*.ts · Сверить значения и порядок
- [x] A30 · `M5.09.r.editor.agent.update.error` · test_a30.py и a30*.ts · Проверить откат
- [x] A31 · `M5.10.r.editor.agent.update.scope` · test_a31.py и a31*.ts · Проверить штатный выход
- [x] A32 · `M5.10.r.editor.agent.update.finalizer` · test_a32.py и a32*.ts · Проверить ошибку и прерывание
- [ ] A33 · `M5.09.r.editor.agent.remove.transform-order` · test_a33.py и a33*.ts · Сверить значения и порядок
- [ ] A34 · `M5.09.r.editor.agent.remove.error` · test_a34.py и a34*.ts · Проверить откат
- [ ] A35 · `M5.10.r.editor.agent.remove.scope` · test_a35.py и a35*.ts · Проверить штатный выход
- [ ] A36 · `M5.10.r.editor.agent.remove.finalizer` · test_a36.py и a36*.ts · Проверить ошибку и прерывание

- Даны две регистрации Promise, когда выполнен reload, тогда новые снимки соответствуют A,B. После снятия B остаётся только A.
- Даны два плагина, когда один падает после правки, тогда его RPC и вклад исчезают, второй продолжает работать.
- Дана временная регистрация Effect, когда область завершается штатно, с ошибкой или прерыванием, тогда reload повторяет постоянный обработчик и не повторяет временный.

## Spec Change Log

## Review Triage Log

## Verification

В продуктовом rust/e2e выполнить python3 -m unittest discover -s tests/agent-context -p 'test_a*.py' и регрессии плагинов, клиента, TUI и моста. В rust проверить fmt, check, clippy, release build и workspace tests. Проверить типы плагинов и моста, в управляющем корне выполнить bun run check. Ожидается успешное завершение.

### Эталон и среда

Значения полей нового агента, сохранение ключа и повторное удаление следуют из закреплённого кода. Механизмы ошибок и очистки подтверждены ранее в M0.53, E6-A2 и E6-A3. Повторный запуск Original не нужен. При переносе SDK из рабочего дерева выяснилось, что он добавляет пять служебных правил external_directory к четырём правилам эталона. Первое обращение к RPC не дало результата, после перехода к сериализуемым снимкам A29 показала девять правил вместо четырёх.

Работа проверена на Linux ARM64 с Bun 1.4.4 и Effect 4.0.0-rc.112. Исполняемый файл получен из продуктового rust через cargo build --release --locked --offline. Для зависимостей моста использована копия rust/bridge-host и rust/legacy-plugin рядом с packages в rust-continuation. Исходники моста сверены с продуктом. У обоих каталогов packages ревизия дерева 96d693ae962f9314d270270d70399989abc46a44. Проверки CLI выполняются в изолированных профилях HOME, XDG и TMPDIR, с отдельными пространствами PID и сетью loopback. Итоги общих проверок относятся к одному исполняемому файлу и одному дереву моста.

Дополнения U1–U3 разделяют видимые правила V2 и исполнение SDK. Внутри callback и через get/list показываются четыре исходных правила плюс явные изменения плагина. При правке на месте и полном копировании с сохранением порядка правила SDK остаются в исполнении. При полной замене без исходного набора действуют правила замены. Приоритет проверен по коду SDK и моста. Публичные тесты сравнивают данные и не выполняют операции с внешними каталогами.

### Акты E6-A4

- [A29 · M5.09.r.editor.agent.update.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.agent.update.transform-order/attempt-05.json) · 5/14 · `b26114c491974166b93c9374651d01d2cf24e706` · Проверены создание, обновление, восстановление ID, четыре базовых правила, добавление, глубокая копия, замена, изменение и вставка правил, снятие регистрации.
- [A30 · M5.09.r.editor.agent.update.error](../../../../../specs/evidence/rust-m5/6-011.editor.agent.update.error/attempt-01.json) · 1/14 · `8faccc0ac0b63dae73d6c81cd56caa3d0cd3ea9f` · Синхронно перехвачен тот же объект исключения, после двух reload подтверждены восстановление полей и правил, изоляция RPC и однократная очистка.
- [A31 · M5.10.r.editor.agent.update.scope](../../../../../specs/evidence/rust-m5/6-012.editor.agent.update.scope/attempt-01.json) · 1/14 · `062fdcfa97ab486a4c8c6f28fd7de9b2f8645093` · Семь областей Effect проверили изменение и создание агентов, видимость правил и автоматическое восстановление после выхода и повторного reload.
- [A32 · M5.10.r.editor.agent.update.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.agent.update.finalizer/attempt-03.json) · 3/14 · `8a0b4669fa27adacd8d097565043d62c81513944` · После точной ошибки и прерывания восстановлены поля, ID и правила. Подтверждены отдельные маркеры и повтор только постоянного обработчика.
