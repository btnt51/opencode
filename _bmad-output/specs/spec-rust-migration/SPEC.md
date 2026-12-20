---
id: SPEC-rust-migration
companions:
  - current-state.md
  - remaining-work.md
  - acceptance.md
  - ../epic-6/scope.md
  - ../../../AGENTS.md
  - ../../../specs/rust-migration.md
  - ../../../specs/rust-migration-tasks.md
  - ../../../specs/rust-delivery-plan.md
  - ../../../specs/rust-atomic-plan.md
  - ../../../specs/rust-atomic-plan-m0-m4.md
  - ../../../specs/rust-atomic-plan-m5-m8.md
  - ../../../specs/rust-original-evidence-policy.md
  - ../../../specs/rust-runtime-adr.md
  - ../../../specs/agent-collaboration.md
  - ../../../specs/subagent-git-workspaces.md
sources: []
---

# Завершение переноса OpenCode V2 на Rust

## Why

Пользователю нужен OpenCode с Rust-ядром, сервером и CLI, сохраняющий привычный
TUI, остальные интерфейсы, данные и существующие JS/TS-плагины. Уже есть принятый
текстовый TUI MVP и отдельные нативные возможности, но полный перенос не принят.
Спецификация отделяет работающие поставки от исследованного эталона и
незавершённых обязательств, чтобы продолжать перенос с проверяемым результатом.
Срез состояния — 17 ноября 2026; реализация M0 сейчас на паузе.

## Capabilities

- **CAP-1 — Существующие интерфейсы**
  - **intent:** Пользователь работает через прежние TUI, web и desktop с Rust backend.
  - **success:** Неизменённые интерфейсы и TUI-плагины проходят M6 startup/session/stream/actions/reconnect/dispose; текстовый MVP остаётся рабочим ограниченным профилем.
- **CAP-2 — Агент и долговечные сессии**
  - **intent:** Агент выполняет запросы, продолжает работу с инструментами и сохраняет подтверждённую историю после перезапуска.
  - **success:** M2 prompt→tool→answer→reopen и весь M3 corpus по inbox, idempotency, Steps/Attempts, Instructions, compaction, claims и jobs проходят без скрытого TS SessionRunner.
- **CAP-3 — Плагины и SDK**
  - **intent:** Существующие публичные JS/TS-плагины и приложения SDK работают без переписывания исходников.
  - **success:** V2 Promise/Effect/host/TUI и legacy unchanged corpus, callbacks/scopes/cleanup, native embedding и Workerd проходят свои M5/M6 gates.
- **CAP-4 — Модели и авторизация**
  - **intent:** Пользователь выбирает Claude через Anthropic API или Claude Agent SDK, OpenAI-совместимые модели и OpenRouter с сохранением настроек и авторизации.
  - **success:** Для выбранных подключений M5 подтверждены каталог, авторизация, обновление ключей доступа, выбор модели, поток, инструменты, продолжение, учёт токенов, ошибки и отмена.
- **CAP-5 — Работа с проектом и устойчивость команд**
  - **intent:** Агент читает и меняет проект, запускает команды и продолжает отвечать после их отказа.
  - **success:** M4 coding/permission/sandbox/network corpus проходит; падение bash не завершает агента, stdout/stderr сохраняются раздельно, timeout/cancel завершают принадлежащие вызову процессы.
- **CAP-6 — Публичные протоколы и инструменты интеграции**
  - **intent:** Существующие CLI, HTTP/SDK, ACP и terminal-потребители сохраняют свои операции.
  - **success:** M6 HTTP/SSE/replay/WebSocket/RPC/forms/PTY/LSP/watchers/service/CLI и отдельный legacy API corpus проходят на согласованном кандидате.
- **CAP-7 — Перенос и возврат данных**
  - **intent:** Пользователь переносит данные на Rust и возвращается на TS без потери новых подтверждённых записей.
  - **success:** M7 rehearsal выполняет WAL backup→dry-run→import→Rust writes→reverse export→реальный TS readback на versioned datasets, включая отказы.
- **CAP-8 — Доработки форка**
  - **intent:** Сохраняются `/goal`, Telegram, прокси отдельных адресатов и ограничения сетевого доступа.
  - **success:** Обязательные success/deny/blocked/cancel/delivery случаи M0.57–60 и M4–M6 подтверждены.
- **CAP-9 — Поставка и переключение**
  - **intent:** Пользователь устанавливает, обновляет и использует Rust как основной backend на поддерживаемой платформе.
  - **success:** M8 platform/installed/offline/performance/canary/rollback gates пройдены; после совместимости отдельно завершено удаление заменённого TS backend.
- **CAP-10 — Управляемое завершение переноса**
  - **intent:** Команда видит доказанный прогресс и может продолжить одну ограниченную задачу с известной точки.
  - **success:** Каждый обязательный parent/leaf связан с критерием, зависимостями, источником К/Н, общим бюджетом 14 попыток и актом; подготовка и частичный профиль не повышают статус полного этапа.

## Constraints

- Для новых V2-проверок на Linux ARM64 выбрана база форка `ec718a9f9ea590753fd6c88721eff165a9c8a7b7` на основе OpenCode 2.3.2 и Bun 1.4.4. Акты на OpenCode 2.0.16 и результаты Direnv на 2.3.1 сохраняют привязки к своим ревизиям. Legacy-контракты учитываются отдельно.
- Действующий порядок: полностью M0 → M2 → M3 → M4, затем M5–M8 по зависимостям. Принятые M1/MVP/дочерние результаты сохраняются.
- Rust владеет Session execution и product state; один data profile имеет одного writer/recovery owner. Bun остаётся совместимым JS runtime.
- Session, bridge, SDK, security и data-инварианты обязательны в полном объёме adopted companions; выбранная библиотека не доказывает их выполнение.
- Bash исполняется в отдельном процессе/process group с отдельными OS pipes stdin/stdout/stderr; trusted-host proof не заменяет sandbox/resource policy.
- Original исследуется по документации, pinned source, тестам и применимым принятым наблюдениям; новый запуск нужен для конкретного пробела. Реальное исполнение Rust остаётся обязательным.
- До квалификации миграции используются отдельные данные. Rollback после Rust writes требует обратного экспорта и TS readback.
- Native embedding/Workerd не заменяются скрытым HTTP/subprocess facade; прежние TS hosts сохраняются до их runtime gates.
- Публичные контракты и генерация Client сохраняются по AGENTS.md; security-политика сверх baseline и schema authority не меняются молча.
- Поведение изменяется по brief-driven workflow. Один атомарный результат и общий лимит 14 попыток сохраняются между агентами, ветками и паузами.

## Non-goals

- В M5 отложены остальные провайдеры и отдельные медиамаршруты по [составу эпика 6](../epic-6/scope.md). Все методы плагинов, включая генерацию, остаются в CAP-3.
- Переписывание TUI, web, Electron или удаление Bun ради «чистого Rust».
- Переписывание console, billing, stats, sites и инфраструктуры; их интеграции остаются в scope.
- Новые clustering/exactly-once/security-гарантии сверх согласованного baseline.
- Новая межсессионная collaboration, Git-окружения сабагентов и JetBrains Air: отдельные возможности после переноса, а не условия M0–M8.

## Success signal

На одном квалифицированном релизном кандидате существующие UI/CLI/SDK и unchanged
плагины работают с Rust; реальная задача изменения проекта, restart, миграция,
новые записи и возврат в TS проходят без потери подтверждённых данных.
M0–M8, включая отдельную завершающую M8.13, закрыты своими актами; installed
артефакты и согласованные performance gates проверены на целевых платформах.

## Open Questions

- **Q1:** Для закреплённой нагрузки Linux ARM64 B01 приняты 23 численных порога и проверено их соответствие повторным замерам Original. Замеры Rust-кандидата остаются отдельным этапом. [Пороги](../../../specs/rust-m0r1-performance-gates-qualification.json), [сверка](../../../specs/rust-m0r2-performance-gate-reconciliation-qualification.json).
- **Q2:** Текущий этап охватывает Linux ARM64 B01, B04, N01 и D06. Linux x86/x64, macOS и Windows отложены по решению пользователя. Вопрос о полной матрице остаётся открытым. [Матрица Linux ARM64](../../../specs/rust-m0r3-platform-arm64-capabilities-qualification.json).
- **Q3:** Для Linux ARM64 закреплены AFT, Magic Context (названный пользователем `metacontext`) и Direnv. Квалификация неизменённых пакетов на закреплённых хостах и покрытие оставшихся методов открыты. [Манифест корпуса](../../../specs/rust-epic1-unchanged-plugin-corpus.json).
