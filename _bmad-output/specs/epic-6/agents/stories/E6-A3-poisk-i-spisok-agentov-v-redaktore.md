---
title: Поиск и список агентов в редакторе
type: feature
created: '2026-12-27'
status: in-progress
baseline_revision: '384bfa67b92b7f913c3e36323b8f0f6f80b0ab3b'
product_baseline: '53c54ddf253d06cd5ae87de0102ebaf01e9f47fb'
review_loop_iteration: 0
followup_review_recommended: false
context: [specs/rust-m5-agent-context-a21-implementation-v1.0.md]
warnings: [multiple-goals]
deferred: []
---

<intent-contract>

## Intent

Проверить чтение редактора внутри agent.transform неизменёнными плагинами V2 через Rust CLI bridge. Установить порядок, видимость изменений и время очистки для Promise и Effect.

## Boundaries & Constraints

Только восемь строк E6-A3 на Linux ARM64 по порядку. Отдельные бюджеты, задания, проверки, ревью, коммиты и акты. Изоляция M4. Без облака и пользовательских данных. Не переходить к E6-A4.

## I/O & Edge-Case Matrix

| Случай | Вход | Результат | Ошибка |
|---|---|---|---|
| get | до и после update, remove | undefined либо текущая запись | отсутствие допустимо |
| list | вставка x,y и выбор y | x,y внутри, y первым снаружи | пустой массив допустим |
| Promise | исключение после чтения | вклад владельца снят | failed, ссылка и публичное сообщение |
| Effect | выход, ошибка, прерывание | временный вклад снят однократно | постоянный остаётся |

</intent-contract>

## Code Map

- Продукт rust/target/seq-refactor-worktree. В rust/bridge-host/sdk.ts и main.ts проверить адаптеры и закрытие. Исправлять только доказанные расхождения.
- В rust/e2e/tests/agent-context/ использовать driver.py и публичные примеры A13–20.
- Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/agent.ts 55–90, state.ts 183–265, plugin.ts 201–207. Порядок редактора следует из исходников. Автоматическая очистка transform наблюдалась в specs/evidence/rust-m5/6-012.agent.transform.scope/original-02/result.json. Перечни 6-011 и 6-012 по ../SPEC.md.

## Tasks & Acceptance

Реализатор проверяет только текущую зарезервированную строку по её заданию. Тесты пишет независимый тестировщик, проверки и учёт ведёт координатор.

Для каждой строки добавить проверку test_aNN.py и плагин aNN*.ts в указанном каталоге. Сохранить акт в specs/evidence/rust-m5/ по исходному псевдониму.

- [x] A21 · `M5.09.r.editor.agent.get.transform-order` · Сверить порядок и значения
- [x] A22 · `M5.09.r.editor.agent.get.error` · Проверить откат
- [x] A23 · `M5.10.r.editor.agent.get.scope` · Проверить выход
- [x] A24 · `M5.10.r.editor.agent.get.finalizer` · Проверить ошибку и прерывание
- [ ] A25 · `M5.09.r.editor.agent.list.transform-order` · Сверить порядок и значения
- [ ] A26 · `M5.09.r.editor.agent.list.error` · Проверить откат
- [ ] A27 · `M5.10.r.editor.agent.list.scope` · Проверить выход
- [ ] A28 · `M5.10.r.editor.agent.list.finalizer` · Проверить ошибку и прерывание

- Дано две регистрации Promise, когда выполнен reload, тогда редактор видит вклады по порядку, после снятия второй остаётся первая.
- Дано два плагина, когда один падает после чтения, тогда его RPC и вклад исчезают, второй продолжает работать.
- Дана временная регистрация Effect, когда область завершается штатно, с ошибкой или прерыванием, тогда reload сохраняет постоянные записи и не повторяет очистку.

## Spec Change Log

Предыдущая остановка из-за незакоммиченных изменений снята после фиксации материалов и проверки обеих веток.

## Review Triage Log

## Verification

В продуктовом rust/e2e запускать python3 -m unittest discover -s tests/agent-context -p 'test_a*.py' и регрессии плагинов, клиента, TUI и моста. В rust выполнить fmt, check, clippy, release build и workspace tests. В управляющем корне выполнить bun run check. Ожидается успешное завершение.

### Среда проверок

Отдельная копия rust/bridge-host и rust/legacy-plugin без изменения исходников использует packages из рабочего дерева rust-continuation. Оба дерева packages имеют Git ID 96d693ae962f9314d270270d70399989abc46a44. При разделении относительных и пакетных импортов между двумя деревьями обе проверки Effect получили HTTP 400 на session.create. При общей привязке прошли обе проверки выбора и освобождения плагинов. Гипотеза о повторной загрузке LayerNode согласуется с результатом, отдельно причина не доказана. Зависимости zod 4.1.8 и pyte 0.8.2 подключены из локальных установок. Публичные проверки запускаются с отдельными HOME, XDG и временными каталогами в пространствах PID и сети с loopback.

Проверка типов копии под /tmp с символьной ссылкой packages выявила двойное разрешение типов. Для bun run typecheck использован временный подкаталог дерева зависимостей с теми же файлами моста, legacy-plugin и локальными зависимостями. Проверка прошла. Три отказа готовности сервера при фоновой компиляции не воспроизвелись при последовательном запуске. Таймауты сохранены.

Проверки A21, 2 плагинов, 5 клиента, 4 TUI и 21 моста завершились успешно. Остаточных дочерних процессов в пространствах PID нет. Ревью A21 без замечаний. Продуктовый коммит 0af587072bd6c029504ddd9af00d870e7dd170ad прошёл общую проверку Rust. Пройдены fmt, check, clippy, release build и 273 теста Cargo. Ещё 11 помечены ignored и требуют отдельного запуска с окружением. bun run check выполнил 35 задач из кеша.

### Акты E6-A3

- [A21 · M5.09.r.editor.agent.get.transform-order](../../../../../specs/evidence/rust-m5/6-011.editor.agent.get.transform-order/attempt-07.json) · 7/14 · `0af587072bd6c029504ddd9af00d870e7dd170ad` · Подтверждены undefined до вставки и после удаления, A,B при reload и только A после снятия B.
- [A22 · M5.09.r.editor.agent.get.error](../../../../../specs/evidence/rust-m5/6-011.editor.agent.get.error/attempt-01.json) · 1/14 · `4dd4ac1ff05b24893bd68c39d165ee0f7dc292ae` · Ошибка после чтения частичного агента сняла вклад и RPC владельца. Здоровый плагин пережил оба reload, очистка однократна.
- [A23 · M5.10.r.editor.agent.get.scope](../../../../../specs/evidence/rust-m5/6-012.editor.agent.get.scope/attempt-01.json) · 1/14 · `1e24222a0073789025dc9d51b36a94a04f605178` · Временная запись исчезла при выходе из области и после reload не вернулась. Постоянная запись и RPC сохранились.
- [A24 · M5.10.r.editor.agent.get.finalizer](../../../../../specs/evidence/rust-m5/6-012.editor.agent.get.finalizer/attempt-01.json) · 1/14 · `6ac18a075945874b48d8bcd99326698a9af2dfe1` · После ошибки и прерывания временные записи удалены, контрольные финализаторы выполнились по одному разу.
