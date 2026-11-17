# Текущее состояние — 17 ноября 2026

Срез получен чтением кода, реестра и актов. Новых application/model/Original/Rust
прогонов в ходе подготовки спецификации не было. PASS ниже относится к указанной
исторической квалификации, а не к новой проверке текущего checkout.

## Где находится работа

| Дерево | Ветка и HEAD на момент среза | Содержание |
| --- | --- | --- |
| Основное `/home/btnt51/ai/opencode` | `rust-foundation`, `78d8a87f07cc50b98e2b32c294dbd20a52134071` | Исходный Rust agent/bridge/serve, общий реестр и последние M0 evidence |
| `rust/target/continuation-worktree` | `rust-continuation`, `9b7bd37558cbf7a59f4e29d3ade2e280ffa44cdb` | Поздняя Rust-реализация TUI API, Instructions, shared Step и инструментов |
| `rust/target/v2-baseline` | закреплённый `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a` | Original V2, относительно которого устанавливается эталон |

Деревья не эквивалентны. В continuation есть `rust/cli/src/tui_api.rs`,
`instructions.rs`, `session_step.rs` и `agent/{read,search,write,formatter,patch,shell,permission,form}.rs`.
Их нет в основном Rust source tree. Наличие скопированных актов в основном дереве
не означает интеграцию этих модулей в его бинарник. Не удалять continuation и не
подменять его непроверенной пересборкой основного дерева.

Фактически workspace содержит один crate `cli`; текущий стек — Tokio, Hyper,
reqwest, rusqlite и Serde. В continuation добавлены зависимости совместимости,
включая `libc`, `ring`, `ryu-js`, tree-sitter/bash. Несколько crates, Axum и Clap
в раннем плане являются предложениями, не выполненными требованиями.

## Счёт по родительским задачам

Источник — 193 уникальные строки основного раздела
[реестра](../../../specs/rust-migration-tasks.md), начиная с `## M0`.
Исторические checkpoint-абзацы и дочерние строки повторно не считаются.

| Этап | Принято | Частично | Открыто | Всего |
| --- | ---: | ---: | ---: | ---: |
| M0 | 30 | 17 | 18 | 65 |
| M1 | 10 | 0 | 0 | 10 |
| M2 | 0 | 9 | 2 | 11 |
| M3 | 0 | 14 | 7 | 21 |
| M4 | 3 | 3 | 10 | 16 |
| M5 | 0 | 9 | 13 | 22 |
| M6 | 0 | 6 | 16 | 22 |
| M7 | 0 | 0 | 13 | 13 |
| M8 | 0 | 0 | 13 | 13 |
| **Итого** | **43** | **58** | **92** | **193** |

Полностью принят только **M1**. Частично и открыто — 150 родителей; это не оценка
оставшегося времени. В M0 приняты M0.01–29 и M0.31, осталось 35 родителей.
CLI matrix: 968 accepted /1 open /969; остаток относится к платформам M0.36.
Числа не являются процентом готовности продукта.

## Уже полученные результаты

| Результат | Принятый объём и доказательство | Что остаётся |
| --- | --- | --- |
| Bun compatibility bridge M1 | Promise/Effect, handles/stream/cancel, instances, reentry, legacy tool/hooks, crash/lifetime и unchanged TUI plugin proof; [акт M1](../../../specs/rust-m1-closure.md) | Все plugin domains, реальный пользовательский corpus, embedded и Workerd |
| Автономный Rust agent | JSONL, отдельная SQLite, HTTP/SSE `/experimental/m2`, native model path; [M2C](../../../specs/rust-m2c-status.md) включает реальный OpenRouter stream/tool/cancel | Полный M2-specific parity и итоговая приёмка M2 |
| Session execution | Scoped FIFO/steering/concurrency/claims/Steps/coordinator; [M3D](../../../specs/rust-m3d-status.md) принимает общий logical-Step путь | Полный Instructions/compaction/controls/jobs/replay и M3 |
| **Настоящий TUI на Rust** | TUI-1–4 text-only приняты: create/prompt/stream, API interrupt, restart/reopen/continuation; corpus10/10 и OpenRouter live; [акт](../../../specs/rust-tui-mvp-status.md) | Полный UI/API parity, coding/tools/permission integration, pagination и migration |
| История TUI | HR1–4: безопасное read-model восстановление старых text-only профилей, corpus13/13; [акт](../../../specs/rust-tui-history-repair-status.md) | Общее crash reconciliation, tool-history/import и неподтверждённые ID |
| Read | M4.01.a: native text/directory read и bounded сравнение; [акт](../../../specs/rust-native-read-status.md) | Attachments/MIME/encoding/platform/resource и полный M4.01 |
| Search/write/patch | Родители M4.02/.03/.04 приняты; [search](../../../specs/rust-native-search-status.md), [write](../../../specs/rust-native-write-status.md), [formatter](../../../specs/rust-native-formatter-status.md), [patch](../../../specs/rust-native-patch-status.md) | Общий coding/TUI путь, остальные policy/config/LSP/snapshot границы |
| Bash | M4.05.a/b: отдельные pipes/process group, output/cwd/env/EOF, exit7, signal11, timeout/cancel и следующий ответ тем же агентом; [акт](../../../specs/rust-native-shell-status.md) | Полный shell/background, interactive stdin, sandbox/resource и UI integration |
| Permissions/forms | M4.07.a и .b: real permission decisions и question/Form, JSONL/HTTP/SSE; [permissions](../../../specs/rust-native-permission-status.md), [forms](../../../specs/rust-native-form-status.md) | Shell/search и прочие permission gates, полный TUI/config/plugin/sandbox путь |
| M0 contracts | Source provider inventory, Config43/paths76/boundaries27; [r01](../../../specs/rust-m0r2-config-profile-reconciliation-status.md). Bounded Core Config/catalog/activation/bootstrap; [r02 reconciliation](../../../specs/rust-m0r2-discovery-closeout-qualification.json) | Native credential acquisition, широкие wire/lifecycle/platform и прочие M0 domains |

Все перечисленные поставки сохраняются. Text-only TUI MVP уже является осязаемым
результатом; его нельзя объявлять отсутствующим из-за непринятого полного M6.
Одновременно отдельные успешные профили не принимают весь перенос автоматически.

## Что находится в процессе

Текущая атомарная задача — `M0.32.r02.direct-auth-resolution`.

- Сохранены paired briefs v1.2, operational supplements v1.3 и фиксированные
  ожидания: 78 cases =49 LLM auth-boundary +29 opaque media/evaluation.
- Карта 43 namespace profiles предполагает 22 literal facade executions и
  21 source-plus-representative composition. Это план покрытия, не 43 runtime PASS.
- Попытки 1 и2 остановились на собственном TypeScript parse. Native target cases: **0**.
- В [общем счётчике](../../../specs/rust-task-attempts.json) попытка3 зарезервирована;
  её исправления и execution ещё не начались. Состояние goal — **paused**.
- Следующее действие после возобновления: исправить тестовую обвязку по root
  recheck v1.3, получить readiness, выполнить один bounded target, проверить
  результаты/cleanup, сверить applicability и пройти независимое ревью.

[Статус и неуспешные попытки](../../../specs/rust-m0r2-native-auth-resolution-status.md)
сохранены; они не доказывают дефект Original или Rust. Проверки документации этой
спецификации не расходуют и не возобновляют зарезервированную native attempt3.

После DIRECT в r02 остаются **ADC, IAM, LOCAL, EXTERNAL**. Пока DIRECT не принят,
всего остаётся пять групп. Login/refresh/logout, полный catalog/model selection
и wire/media сохраняют собственных владельцев, не исчезают после discovery.

## Правила чтения текущего состояния

Код доказывает наличие реализации; акт — конкретный объём принятого результата;
таблица реестра — статус родителя. Исторический «текущий checkpoint» не определяет
сегодняшнюю очередь. Последнее указание пользователя M0→M2→M3→M4 заменяет старое
разрешение ранних MVP/M4 поставок, не отменяя полученную реализацию.

В обоих деревьях остаётся чужая незакоммиченная работа по auth/MCP и shell permissions;
в continuation также есть незавершённые тесты и локальные служебные файлы. Её не
объединяют с данной спецификацией и не объявляют принятой.
