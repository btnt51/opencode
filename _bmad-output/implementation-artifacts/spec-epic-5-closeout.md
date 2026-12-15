---
title: 'Завершение эпика 5 и приёмка M4'
type: feature
created: '2026-12-15'
status: in-progress
baseline_revision: '36d3e9223d0917ab7d9dce4fada2c77a6ef8ac1e'
product_baseline: 'afa992bc86c4c3b6359b70a1a3e059e0c5dfaa0d'
review_loop_iteration: 0
followup_review_recommended: false
context: [specs/rust-original-evidence-policy.md, specs/rust-m4-closeout-implementation-v1.1.md]
warnings: [multiple-goals]
deferred: []
---

<intent-contract>

## Intent

Приняты 45 историй M4. Требуется подтвердить поведение shell при явном выводе синтетического ключа и выполнить реальную правку проекта с проверкой в одной сессии. Завершить эпик после сверки обязательных сценариев и ревью.

## Boundaries & Constraints

Linux ARM64, Original 2.3.2. Решение пользователя о диагностике от 15 декабря сохраняет явно напечатанные данные. Использовать изолированные временные каталоги и локальную модель. Профиль coding включается явно. Не менять defaults, не ослаблять permission и явно заданную policy, не приписывать гарантий sandbox доверенному исполнению. Один активный бюджет, до 14 попыток по каждому ID. Проверка не распространяется на посторонние процессы или произвольный JS.

## I/O & Edge-Case Matrix

| Вход | Результат | Ошибка |
| --- | --- | --- |
| Команда читает тестовую строку из файла и выводит в оба потока | Строки с LF остаются у клиента и модели, exit 7 | Новая команда сессии доступна, служебный stderr не раскрывает строку |
| Недопустимый профиль инструментов | Ненулевой код | INVALID_ARGUMENTS без ключа |
| Разрешённые read, edit и shell | old меняется на new, проверка возвращает CHECK_OK | Нет ложного успеха |
| Запрет edit | Сохраняются исходные байты | Клиент и модель получают отказ, агент продолжает работу |

</intent-contract>

## Code Map

- Продукт в `rust/target/seq-refactor-worktree`, ветка epic-five. В `rust/cli/src/agent.rs` разбираются параметры, в `rust/cli/src/agent/logical.rs` около 636, 659 и 1142 выбираются вызовы и список инструментов. Переиспользовать read, write, shell и permission. В `rust/cli/src/agent/shell.rs` за выполнение и потоки отвечают execute, run и Pipe::output.
- `specs/evidence/rust-m4-shell-environment-redaction/attempt-02.json` содержит наблюдение 2.3.2. Для общего сценария ранее зафиксированы лишь отдельные операции. До нового запуска Original записать недоказанный эффект и вход.
- В `rust/e2e/tests/native-shell/test_shell.py` и `native-permission/test_permission.py` доступны транспорт JSONL и локальный провайдер. Тесты принадлежат отдельному тестировщику.

## Tasks & Acceptance

Текущая авторизация — 5-049. Исполнитель меняет только production в пределах задания из context, тестировщик владеет тестами, координатор проводит проверки, ведёт документы и счётчик.

- [x] 5-026. В `rust/e2e/tests/epic5-closeout/` проверить граничные случаи вывода, диагностику и очистку на публичном CLI.
- [x] 5-047. В `rust/cli/src/agent.rs` и `rust/cli/src/agent/logical.rs` добавить явный профиль coding для одной Session. Проверить реальные чтение и правку.
- [x] 5-048. В `rust/e2e/tests/epic5-closeout/` проверить запуск команды.
- [x] 5-049. Там же проверить отказ изменения.
- [ ] 5-050. Там же подтвердить очистку процессов.
- [ ] 5-051. Связать 17 ID из `_bmad-output/implementation-artifacts/epic-1-execution.json` с квалификациями и результатами в `specs/evidence/rust-m4-final/coverage.json`.
- [ ] 5-052. Сверить акты зависимостей в `specs/rust-task-attempts.json`, записать `specs/evidence/rust-m4-final/closure-act.json` и обновить статус в `specs/rust-migration-tasks.md` только после проверок.

- Given синтетический ключ в тестовом файле, when команда печатает его и завершается с кодом 7, then вывод, события, история и запрос модели сохраняют данные, диагностика безопасна и следующий запрос успешен.
- Given тестовый проект, when агент читает, редактирует и проверяет файл, then подтверждены байты, вывод, статус и продолжение в одной Session.
- Given правило deny, when агент пытается изменить файл, then наблюдаются отказ, неизменный проект и успешное продолжение.
- Given завершённые сценарии, when закрываются процессы, then подтверждены очистка и отсутствие принадлежащих задаче потомков.
- Given все акты M4, when проверяются обязательные ID, then каждый вывод связан с фактическим результатом, а пробелы исключают приёмку.

## Spec Change Log

## Review Triage Log

5-047. Исправлен один тест уровня P2. Валидный частный адрес из 5-020 устранил ложную причину отказа. Повторный запуск и проверка замечания прошли.

## Verification

Публичные Python unittest из rust, при изменениях Rust также cargo fmt --all -- --check, cargo test --release --workspace --locked --offline и cargo clippy --release --workspace --all-targets --locked --offline -- -D warnings. Из корня bun run check. Сохранить реальные проверки клиента и плагина, сверить эффекты, контрольные суммы и ревью.

**5-026, 5/14.** В Rust и Original явный вывод синтетического ключа сохранился в потоках команды, событиях, истории и запросе модели. Служебный stderr и отдельная ошибка INVALID_ARGUMENTS ключ не содержали. Пройдены 2 публичных теста, 6 регрессий, 35 задач bun run check и ревью. [Акт](../../specs/evidence/rust-m4-shell-environment-redaction/attempt-05.json).

**5-047, 8/14.** Профиль coding читает и редактирует файл в одной Session. Байты и тексты для модели совпали с 2.3.2. После сжатия истории сохранились четыре инструмента. Неподдерживаемые сочетания отклонены. Все регрессии и повторное ревью прошли. [Акт](../../specs/evidence/rust-m4-final/5-047/attempt-08.json).

**5-048, 1/14.** В одной Session после редактирования агент запустил проверку value.txt. Оба продукта вернули CHECK_OK с LF и код 0. Пройдены проверка Rust, сверка сохранённого Original и ревью. [Акт](../../specs/evidence/rust-m4-final/5-048/attempt-01.json).

**5-049, 1/14.** Оба агента прочли value.txt и вернули точный отказ permission.rejected. Исходные байты сохранились при всех четырёх обращениях к модели и после нового запроса. Пройдены четыре регрессии permissions и ревью. [Акт](../../specs/evidence/rust-m4-final/5-049/attempt-01.json).
