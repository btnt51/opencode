---
status: draft
validation: structural-pass
readiness_open_checks: 4
auto_execution_allowed: false
stepsCompleted: [step-01-validate-prerequisites, step-02-design-epics, step-03-create-stories, step-04-final-validation]
inputDocuments: ["_bmad-output/specs/spec-rust-migration/SPEC.md", "_bmad-output/specs/spec-rust-migration/current-state.md", "_bmad-output/specs/spec-rust-migration/remaining-work.md", "_bmad-output/specs/spec-rust-migration/acceptance.md", "specs/rust-migration-tasks.md", "specs/rust-atomic-plan-m0-m4.md", "specs/rust-atomic-plan-m5-m8.md", "specs/rust-runtime-adr.md", "specs/rust-original-evidence-policy.md", "AGENTS.md"]
---

# opencode — Rust migration - Epic Breakdown

## Overview

Режим: unattended documentation по явному запросу bmad-build-auto. Источник выбран пользователем: spec-rust-migration со всеми его companions. Подготовка backlog не разрешает implementation или автоматическую смену goal pause.


This document provides the complete epic and story breakdown for opencode — Rust migration, decomposing the requirements from the PRD, UX Design if it exists, and Architecture requirements into implementable stories.

## Requirements Inventory

### Functional Requirements

FR1: Сохранить существующие TUI, web, desktop и их публичные пользовательские сценарии (CAP-1).
FR2: Сохранить durable Session admission/delivery, first-admission-wins, queue/steer и pending controls (CAP-2).
FR3: Сохранить logical Steps/Physical Attempts, retry, continuation и allowances (CAP-2).
FR4: Сохранить Instructions state/blobs/epochs, unavailable sources и native compaction (CAP-2).
FR5: Сохранить claims, managed restart, interruption, jobs и replay (CAP-2).
FR6: Выполнять неизменённые V2 Promise/Effect/host/TUI плагины с editors/hooks/scopes/reentry/cleanup (CAP-3).
FR7: Поддержать старые публичные JS/TS plugin entrypoints без переписывания исходников (CAP-3).
FR8: Сохранить clients, same-process embedding и отдельный Workerd runtime (CAP-3).
FR9: Сохранить provider configuration, discovery/auth/refresh/logout, catalog и model selection (CAP-4).
FR10: Сохранить LLM text/tools/usage/cache/reasoning/continuation/error/stream/cancel (CAP-4).
FR11: Сохранить перечни медиа M0.34. В M5 отдельные медиамаршруты отложены, API генерации плагинов обязателен (CAP-3, CAP-4).
FR12: Сохранить read/search/write/edit/formatter/patch/snapshot/revert проектных файлов (CAP-5).
FR13: Запускать bash с раздельными pipes и продолжать тем же агентом после crash/timeout/cancel (CAP-5).
FR14: Сохранить permissions/forms и filesystem/network/env/resource policy, включая deny/cleanup (CAP-5).
FR15: Сохранить HTTP/SSE/replay/WebSocket/RPC, auth/CORS/Location и legacy API (CAP-6).
FR16: Сохранить PTY/persistent terminals/LSP/watchers и их lifecycle (CAP-6).
FR17: Сохранить CLI/service/ACP и интеграции существующих consumers (CAP-6).
FR18: Перенести versioned data с WAL-consistent backup/dry-run/schema validation (CAP-7).
FR19: Обеспечить reverse export и TS readback новых Rust-записей без потерь (CAP-7).
FR20: Сохранить /goal complete/blocked и Telegram/per-destination proxy/restricted networking (CAP-8).
FR21: Обеспечить platform artifacts, установку/update/uninstall/offline start/canary/rollback (CAP-9).
FR22: Квалифицировать performance, Rust default и отдельно завершить удаление заменённого TS backend (CAP-9).
FR23: Связать каждый обязательный ID с критериями, зависимостями, К/Н, актом и общим бюджетом14 (CAP-10).
FR24: Сохранить MCP transport connect/list/call/cancel/disconnect и auth/refresh/reconnect (CAP-3/CAP-4).
FR25: Сохранить skills/commands/VCS/worktree/workspace/websearch/codemode/reference публичные операции и ограничения (CAP-3).

### NonFunctional Requirements

NFR1: Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a/OpenCode2.0.16/Bun1.4.2; legacy отдельно.
NFR2: Один product writer/recovery owner; Rust владеет execution/state, Bun не скрывает TS SessionRunner.
NFR3: Сначала полностью M0→M2→M3→M4; M1 и принятые дочерние поставки переиспользуются.
NFR4: Original: документация→pinned source→тесты→применимые принятые наблюдения→только named gap run; К не равно Н.
NFR5: Сохранять generation handles, bounded payload/backpressure, cancellation/deadlines и reentrant callback без DB lock.
NFR6: Permission allow не отменяет deny; отсутствие требуемой изоляции даёт отказ, не silent fallback.
NFR7: Падение bash не завершает агент; owned process group и отдельные stdin/stdout/stderr обязательны.
NFR8: Численные performance gates и полная platform matrix фиксируются владельцами M0.62/.36, не выдумываются.
NFR9: Отдельные development DB; reverse export после новых записей обязателен до продуктового rollout.
NFR10: Full plugin/client compatibility доказывается unchanged corpus; SDK/Workerd не заменяются скрытым HTTP.
NFR11: Полный кандидат проходит Rust fmt/check/Clippy/tests/build, canonical Bun check и обязательные e2e; недоступный gate не PASS.
NFR12: Один атомарный результат, pairedbriefs, fresh publictester, role ownership, review и значимые scoped commits;14 попыток без сброса.
NFR13: Не менять UI/Bun/schema authority/security guarantees молча; будущие collaboration/Git/Air не входят в M0–M8.
NFR14: Не терять текущие незакоммиченные файлы; paused goal/зарезервированная attempt3 не возобновляются декомпозицией.

### Additional Requirements

- Brownfield: использовать SPEC и adopted architecture/plan contracts вместо создания дублирующих PRD/architecture.
- Нет greenfield starter; сохранять оба рабочих дерева и настоящий text-only TUI MVP.
- Использовать существующие task IDs/акты/budget_id; CAP и phase status не меняются от новой нумерации историй.
- Q1/Q2/Q3 разрешаются существующими research/results M0.62/.36/.53/.54; downstream gates остаются закрыты до их доказательств.

### UX Design Requirements

UX-DR1: Сохранить существующий production TUI и его реальные create/prompt/stream/interrupt/reopen сценарии.
UX-DR2: Неподдерживаемые обязательные действия дают явный отказ; text-only MVP не выдаётся за coding/TUI parity.
UX-DR3: TUI-плагины сохраняют rendering/commands/keybindings/lifecycle; новые визуальные компоненты не вводятся этим планом.

### FR Coverage Map

FR1: Epic 1 (M0), Epic 7 (M6)
FR2: Epic 1 (M0), Epic 3 (M2), Epic 4 (M3)
FR3: Epic 1 (M0), Epic 3 (M2), Epic 4 (M3)
FR4: Epic 1 (M0), Epic 4 (M3)
FR5: Epic 1 (M0), Epic 4 (M3)
FR6: Epic 1 (M0), Epic 2 (M1), Epic 6 (M5)
FR7: Epic 1 (M0), Epic 2 (M1), Epic 6 (M5)
FR8: Epic 1 (M0), Epic 2 (M1), Epic 6 (M5), Epic 7 (M6)
FR9: Epic 1 (M0), Epic 3 (M2), Epic 6 (M5)
FR10: Epic 1 (M0), Epic 3 (M2), Epic 6 (M5)
FR11: Epic 1 (M0), Epic 6 (M5)
FR12: Epic 1 (M0), Epic 5 (M4)
FR13: Epic 1 (M0), Epic 5 (M4)
FR14: Epic 1 (M0), Epic 5 (M4), Epic 7 (M6)
FR15: Epic 1 (M0), Epic 7 (M6)
FR16: Epic 1 (M0), Epic 7 (M6)
FR17: Epic 1 (M0), Epic 3 (M2), Epic 7 (M6)
FR18: Epic 1 (M0), Epic 8 (M7)
FR19: Epic 1 (M0), Epic 8 (M7)
FR20: Epic 1 (M0), Epic 6 (M5), Epic 7 (M6)
FR21: Epic 1 (M0), Epic 9 (M8)
FR22: Epic 1 (M0), Epic 9 (M8)
FR23: Epic 1 (M0), Epic 2 (M1), Epic 3 (M2), Epic 4 (M3), Epic 5 (M4), Epic 6 (M5), Epic 7 (M6), Epic 8 (M7), Epic 9 (M8)

FR24: Epic1 (reference), Epic6 (implementation) — MCP transport/auth.
FR25: Epic1 (reference), Epic6 (implementation) — skills/VCS/workspaces/extensions.

## Epic List

### Epic 1: Проверяемый эталон безопасного переноса

**Legacy phase:** `M0`. Команда получает конечные доказанные контракты, чтобы Rust можно было принимать без догадок и повторного аудита уже принятого.

**FRs covered:** FR1, FR2, FR3, FR4, FR5, FR6, FR7, FR8, FR9, FR10, FR11, FR13, FR14, FR15, FR16, FR17, FR18, FR19, FR20, FR21, FR22, FR23, FR24, FR25.

**Зависимости:** выполняется текущая очередь M0; новые неизвестные закрепляются у своих владельцев.

### Epic 2: Существующие плагины продолжают работать

**Legacy phase:** `M1`. Неизменённые sample Promise/Effect/legacy/TUI плагины работают через принятый compatibility bridge; готовая readiness сохраняется.

**FRs covered:** FR6, FR7, FR8, FR23.

**Зависимости:** уже принятая foundation/readiness; повторное исполнение не требуется.

### Epic 3: Автономный запрос от ввода до сохранённого ответа

**Legacy phase:** `M2`. Пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**FRs covered:** FR2, FR3, FR6, FR10, FR17, FR23.

**Зависимости:** M0, M1.

### Epic 4: Сессия продолжает работу после очередей и сбоев

**Legacy phase:** `M3`. Пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**FRs covered:** FR2, FR3, FR4, FR5, FR6, FR23.

**Зависимости:** M2.

### Epic 5: Агент изменяет проект и переживает сбои команд

**Legacy phase:** `M4`. Пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**FRs covered:** FR12, FR13, FR14, FR23.

**Зависимости:** M3.

### Epic 6: Поддерживаемые модели и плагины доступны без переписывания

**Legacy phase:** `M5`. Пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**FRs covered:** FR6, FR7, FR9, FR10, FR11, FR20, FR23, FR24, FR25.

**Зависимости:** M3, M4.

### Epic 7: Привычные интерфейсы и интеграции работают с Rust

**Legacy phase:** `M6`. Пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**FRs covered:** FR1, FR6, FR8, FR14, FR15, FR16, FR17, FR20, FR23.

**Зависимости:** M4, M5.

### Epic 8: Данные переносятся и возвращаются без потерь

**Legacy phase:** `M7`. Пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**FRs covered:** FR18, FR19.

**Зависимости:** M6.

### Epic 9: Rust устанавливается и становится основным backend

**Legacy phase:** `M8`. Пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**FRs covered:** FR21, FR22.

**Зависимости:** M6, M7.



## Как читать и выполнять backlog

Эпики соответствуют существующим M0–M8. Здесь только незавершённые конкретные атомарные результаты и одна историческая M1 story; уже принятые строки сохранены в source map, не назначены заново. Число историй не является новым числом родительских задач или процентом готовности.

**Каталог:** [stories.json](rust-migration/stories.json) содержит исходный ID/строку, parent status, зависимости, критерий, бюджет и кандидатные write surfaces. Новый BMAD ID не переименовывает legacy task или budget_id. Полные обязательства source row и SPEC сохраняются.

**Запуск:** этот документ не снимает goal pause. Все новые истории имеют execution_allowed=false: перед реализацией нужен конкретный dispatch, выполненные gates и paired briefs; пути ниже — существующие поверхности для уточнения ownership, не разрешение всем ролям писать туда. Tester владеет только тестами. Ограничение14 применяется к исходному логическому заданию, не создаётся заново для BMAD номера.

**Семейства:** шаблоны с inventory placeholders не являются исполняемыми историями. Их точные экземпляры создаются после принятого manifest; они перечислены отдельно и не получают выдуманные ID/model/protocol/OS значения. Q1–Q3 разрешаются владельцами M0.62/.36/.53/.54, а не предположениями.

**Порядок:** M0→M2→M3→M4, затем M5–M8; M1 уже принят. Внутри эпика используются dependency edges, затем исходный порядок. Принятые exact K/N reuse применяются до новых Original runs. Full phase gates не заменяются одним leaf.

## Epic 1: Проверяемый эталон безопасного переноса

Команда получает конечные доказанные контракты, чтобы Rust можно было принимать без догадок и повторного аудита уже принятого.

**Legacy phase:** `M0`. **Историй:** 174. **FR:** FR1, FR2, FR3, FR4, FR5, FR6, FR7, FR8, FR9, FR10, FR11, FR13, FR14, FR15, FR16, FR17, FR18, FR19, FR20, FR21, FR22, FR23, FR24, FR25. Все NFR обязательны в относящемся scope.

### Story 1.1: Первое native-разрешение авторизации

**ID:** `1-001` · **Legacy:** `M0.32.r02.direct-auth-resolution` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `paused`.

As a разработчик переноса,
I want Первое native-разрешение авторизации,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r01.
**When** выполнен ограниченный результат `M0.32.r02.direct-auth-resolution` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** 78 фиксированных случаев:49 LLM auth-boundary и29 opaque first-auth с owned401. Все обязательные headers/errors/capture counts,43-profile applicability и scope/listener/process/root cleanup подтверждены; independent review CLEAR. Не принимать whole r02 или ADC/IAM этим результатом.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.32.r01.
**Источник:** [specs/rust-m0r2-native-auth-resolution-public-operation-v1.1.md, строка 1](../../specs/rust-m0r2-native-auth-resolution-public-operation-v1.1.md).
**Поверхности для brief:** `rust/e2e/tests/native-auth-resolution/`.

### Story 1.2: Первое получение Vertex ADC credentials

**ID:** `1-002` · **Legacy:** `M0.32.r02.GAP-ADC` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Первое получение Vertex ADC credentials,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r01.
**When** выполнен ограниченный результат `M0.32.r02.GAP-ADC` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Установлены initial express/token/custom/default ADC result/failure по accepted claim matrix; есть достаточные К и применимые Н без реальных user credentials. Default acquisition не подменяется project eligibility.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-001 / M0.32.r02.direct-auth-resolution.
**Остальные source gates:** M0.32.r01.
**Источник:** [specs/evidence/rust-m0r2-discovery-closeout/coverage1.json, строка 1](../../specs/evidence/rust-m0r2-discovery-closeout/coverage1.json).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.3: Первое получение Bedrock/Mantle credentials

**ID:** `1-003` · **Legacy:** `M0.32.r02.GAP-IAM` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Первое получение Bedrock/Mantle credentials,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r01.
**When** выполнен ограниченный результат `M0.32.r02.GAP-IAM` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Установлены bearer/static/default-chain firstresult/failure; native Config, helper и legacy границы различаются, AWS profile eligibility не выдаётся за acquisition. Нужные Н получены без user credentials.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-001 / M0.32.r02.direct-auth-resolution.
**Остальные source gates:** M0.32.r01.
**Источник:** [specs/evidence/rust-m0r2-discovery-closeout/coverage1.json, строка 1](../../specs/evidence/rust-m0r2-discovery-closeout/coverage1.json).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.4: Первичное обнаружение локальных моделей

**ID:** `1-004` · **Legacy:** `M0.32.r02.GAP-LOCAL` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Первичное обнаружение локальных моделей,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r01.
**When** выполнен ограниченный результат `M0.32.r02.GAP-LOCAL` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Core-only lmstudio/ollama/vllm initial no-key discovery/availability/failure доказаны на owned endpoints; отсутствие native namespace не означает unsupported. Полный catalog r05 не создаёт обратную зависимость.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-001 / M0.32.r02.direct-auth-resolution.
**Остальные source gates:** M0.32.r01.
**Источник:** [specs/evidence/rust-m0r2-discovery-closeout/coverage1.json, строка 1](../../specs/evidence/rust-m0r2-discovery-closeout/coverage1.json).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.5: Initial provider/SDK loading boundary

**ID:** `1-005` · **Legacy:** `M0.32.r02.GAP-EXTERNAL` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Initial provider/SDK loading boundary,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r01.
**When** выполнен ограниченный результат `M0.32.r02.GAP-EXTERNAL` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Пять r02initial contexts SDK-FACTORY/PROVIDER-SDK-CALLBACK/PROVIDER-DEFERRED/PROVIDER-AUTH-HELPERS/SDK-DISPATCH имеют initial outcome/error;20broader lifecycle/platform contexts сохраняют owners. Не ждать whole M0.55/.56 циклически.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-001 / M0.32.r02.direct-auth-resolution.
**Остальные source gates:** M0.32.r01.
**Источник:** [specs/evidence/rust-m0r2-discovery-closeout/coverage1.json, строка 1](../../specs/evidence/rust-m0r2-discovery-closeout/coverage1.json).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.6: Login/token/refresh по одному provider lifecycle.

**ID:** `1-006` · **Legacy:** `M0.32.r03` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Login/token/refresh по одному provider lifecycle,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r02.
**When** выполнен ограниченный результат `M0.32.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Login/token/refresh по одному provider lifecycle.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-002 / M0.32.r02.GAP-ADC, 1-005 / M0.32.r02.GAP-EXTERNAL, 1-003 / M0.32.r02.GAP-IAM, 1-004 / M0.32.r02.GAP-LOCAL, 1-001 / M0.32.r02.direct-auth-resolution.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 256](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.7: Logout/removal и последующее состояние.

**ID:** `1-007` · **Legacy:** `M0.32.r04` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Logout/removal и последующее состояние,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r03.
**When** выполнен ограниченный результат `M0.32.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Logout/removal и последующее состояние.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-006 / M0.32.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 257](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.8: Metadata/catalog для одного provider/model family из inventory.

**ID:** `1-008` · **Legacy:** `M0.32.r05` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Metadata/catalog для одного provider/model family из inventory,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r01.
**When** выполнен ограниченный результат `M0.32.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Metadata/catalog для одного provider/model family из inventory.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-007 / M0.32.r04.
**Остальные source gates:** M0.32.r01.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 258](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.9: Model selection, unknown model и ошибки, один provider route.

**ID:** `1-009` · **Legacy:** `M0.32.r06` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Model selection, unknown model и ошибки, один provider route,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r05.
**When** выполнен ограниченный результат `M0.32.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Model selection, unknown model и ошибки, один provider route.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-008 / M0.32.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 259](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.10: Reconcile leaf IDs с полным provider inventory.

**ID:** `1-010` · **Legacy:** `M0.32.r07` · **Parent:** `M0.32` · **FR:** FR9, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile leaf IDs с полным provider inventory,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.r01–M0.32.r06.
**When** выполнен ограниченный результат `M0.32.r07` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile leaf IDs с полным provider inventory.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-002 / M0.32.r02.GAP-ADC, 1-005 / M0.32.r02.GAP-EXTERNAL, 1-003 / M0.32.r02.GAP-IAM, 1-004 / M0.32.r02.GAP-LOCAL, 1-001 / M0.32.r02.direct-auth-resolution, 1-006 / M0.32.r03, 1-007 / M0.32.r04, 1-008 / M0.32.r05, 1-009 / M0.32.r06.
**Остальные source gates:** M0.32.r01.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 260](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.11: Инвентаризация протоколов: frozen ID каждому baseline protocol и capability matrix.

**ID:** `1-011` · **Legacy:** `M0.33.r01` · **Parent:** `M0.33` · **FR:** FR10, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Инвентаризация протоколов: frozen ID каждому baseline protocol и capability matrix,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31.
**When** выполнен ограниченный результат `M0.33.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Инвентаризация протоколов: frozen ID каждому baseline protocol и capability matrix.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.31.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 261](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.12: Enumerate exact inline/stream/queued media routes.

**ID:** `1-012` · **Legacy:** `M0.34.r01` · **Parent:** `M0.34` · **FR:** FR11, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Enumerate exact inline/stream/queued media routes,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31.
**When** выполнен ограниченный результат `M0.34.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Enumerate exact inline/stream/queued media routes.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.31.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 268](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.13: Pin historical legacy dev source/version/entrypoints.

**ID:** `1-013` · **Legacy:** `M0.35.r01` · **Parent:** `M0.35` · **FR:** FR7, FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Pin historical legacy dev source/version/entrypoints,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: source history.
**When** выполнен ограниченный результат `M0.35.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Pin historical legacy dev source/version/entrypoints.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 273](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.14: Freeze supported OS/architecture/runtime tuple list from release support.

**ID:** `1-014` · **Legacy:** `M0.36.r01` · **Parent:** `M0.36` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Freeze supported OS/architecture/runtime tuple list from release support,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: release inventory.
**When** выполнен ограниченный результат `M0.36.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Freeze supported OS/architecture/runtime tuple list from release support.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 279](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.15: One HTTP operation × successful request/result and defaults.

**ID:** `1-015` · **Legacy:** `M0.38.r01` · **Parent:** `M0.38` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want One HTTP operation × successful request/result and defaults,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31, operation inventory.
**When** выполнен ограниченный результат `M0.38.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One HTTP operation × successful request/result and defaults.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.31.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 290](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.16: One anonymized fixture per supported source schema, list exact versions first.

**ID:** `1-016` · **Legacy:** `M0.49.r01` · **Parent:** `M0.49` · **FR:** FR18, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want One anonymized fixture per supported source schema, list exact versions first,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: source DB inventory.
**When** выполнен ограниченный результат `M0.49.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One anonymized fixture per supported source schema, list exact versions first.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 358](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.17: Freeze all current V2 public plugin domain/method IDs.

**ID:** `1-017` · **Legacy:** `M0.53.r01` · **Parent:** `M0.53` · **FR:** FR6, FR24, FR25, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Freeze all current V2 public plugin domain/method IDs,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31.
**When** выполнен ограниченный результат `M0.53.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Freeze all current V2 public plugin domain/method IDs.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.31.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 373](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.18: Per Workerd entrypoint/runtime invocation.

**ID:** `1-018` · **Legacy:** `M0.56.r03` · **Parent:** `M0.56` · **FR:** FR8, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per Workerd entrypoint/runtime invocation,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31.
**When** выполнен ограниченный результат `M0.56.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per Workerd entrypoint/runtime invocation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.31.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 390](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.19: Один protocol × text request/response.

**ID:** `1-019` · **Legacy:** `M0.33.r02` · **Parent:** `M0.33` · **FR:** FR10, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Один protocol × text request/response,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.r01.
**When** выполнен ограниченный результат `M0.33.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один protocol × text request/response.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-011 / M0.33.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 262](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.20: Один protocol × tool call/result.

**ID:** `1-020` · **Legacy:** `M0.33.r03` · **Parent:** `M0.33` · **FR:** FR10, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Один protocol × tool call/result,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.r01.
**When** выполнен ограниченный результат `M0.33.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один protocol × tool call/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-011 / M0.33.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 263](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.21: Один protocol × usage/cache/reasoning mapping.

**ID:** `1-021` · **Legacy:** `M0.33.r04` · **Parent:** `M0.33` · **FR:** FR10, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Один protocol × usage/cache/reasoning mapping,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.r01.
**When** выполнен ограниченный результат `M0.33.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один protocol × usage/cache/reasoning mapping.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-011 / M0.33.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 264](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.22: Один protocol × provider errors/continuation.

**ID:** `1-022` · **Legacy:** `M0.33.r05` · **Parent:** `M0.33` · **FR:** FR10, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Один protocol × provider errors/continuation,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.r01.
**When** выполнен ограниченный результат `M0.33.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один protocol × provider errors/continuation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-011 / M0.33.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 265](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.23: Один protocol × stream EOF/cancel.

**ID:** `1-023` · **Legacy:** `M0.33.r06` · **Parent:** `M0.33` · **FR:** FR10, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Один protocol × stream EOF/cancel,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.r01.
**When** выполнен ограниченный результат `M0.33.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один protocol × stream EOF/cancel.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-011 / M0.33.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 266](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.24: Per route: inline body/result/error witness.

**ID:** `1-024` · **Legacy:** `M0.34.r02` · **Parent:** `M0.34` · **FR:** FR11, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per route: inline body/result/error witness,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.34.r01.
**When** выполнен ограниченный результат `M0.34.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per route: inline body/result/error witness.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-012 / M0.34.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 269](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.25: Per streaming route: framing/decoder/end/cancel.

**ID:** `1-025` · **Legacy:** `M0.34.r03` · **Parent:** `M0.34` · **FR:** FR11, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per streaming route: framing/decoder/end/cancel,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.34.r01.
**When** выполнен ограниченный результат `M0.34.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per streaming route: framing/decoder/end/cancel.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-012 / M0.34.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 270](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.26: Per queued route: submit/poll/resume/cancel/terminal errors.

**ID:** `1-026` · **Legacy:** `M0.34.r04` · **Parent:** `M0.34` · **FR:** FR11, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per queued route: submit/poll/resume/cancel/terminal errors,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.34.r01.
**When** выполнен ограниченный результат `M0.34.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per queued route: submit/poll/resume/cancel/terminal errors.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-012 / M0.34.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 271](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.27: One leaf per legacy API operation (inventory then case) with request, result and errors.

**ID:** `1-027` · **Legacy:** `M0.35.r02` · **Parent:** `M0.35` · **FR:** FR7, FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want One leaf per legacy API operation (inventory then case) with request, result and errors,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.35.r01.
**When** выполнен ограниченный результат `M0.35.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One leaf per legacy API operation (inventory then case) with request, result and errors.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-013 / M0.35.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 274](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.28: One leaf per legacy plugin hook/option/tool entrypoint.

**ID:** `1-028` · **Legacy:** `M0.35.r03` · **Parent:** `M0.35` · **FR:** FR7, FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want One leaf per legacy plugin hook/option/tool entrypoint,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.35.r01.
**When** выполнен ограниченный результат `M0.35.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One leaf per legacy plugin hook/option/tool entrypoint.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-013 / M0.35.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 275](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.29: Установить контракт legacy import/auth lifecycle по документации, коду и тестам прежней dev; наблюдаемые эффекты относятся к M0.54.

**ID:** `1-029` · **Legacy:** `M0.35.r04` · **Parent:** `M0.35` · **FR:** FR7, FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Установить контракт legacy import/auth lifecycle по документации, коду и тестам прежней dev; наблюдаемые эффекты относятся к M0.54,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.35.r01.
**When** выполнен ограниченный результат `M0.35.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Установить контракт legacy import/auth lifecycle по документации, коду и тестам прежней dev; наблюдаемые эффекты относятся к M0.54.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-013 / M0.35.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 276](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.30: Установить декларации и ограничения legacy shell/SDK/TUI entrypoints; фактическое исполнение относится к M0.54.

**ID:** `1-030` · **Legacy:** `M0.35.r05` · **Parent:** `M0.35` · **FR:** FR7, FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Установить декларации и ограничения legacy shell/SDK/TUI entrypoints; фактическое исполнение относится к M0.54,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.35.r01.
**When** выполнен ограниченный результат `M0.35.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Установить декларации и ограничения legacy shell/SDK/TUI entrypoints; фактическое исполнение относится к M0.54.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-013 / M0.35.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 277](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.31: Per tuple: build/start/version/exit.

**ID:** `1-031` · **Legacy:** `M0.36.r02` · **Parent:** `M0.36` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per tuple: build/start/version/exit,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.r01.
**When** выполнен ограниченный результат `M0.36.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per tuple: build/start/version/exit.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 280](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.32: Per tuple: filesystem/process/network/PTY/UI capabilities as applicable.

**ID:** `1-032` · **Legacy:** `M0.36.r03` · **Parent:** `M0.36` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per tuple: filesystem/process/network/PTY/UI capabilities as applicable,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.r01.
**When** выполнен ограниченный результат `M0.36.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per tuple: filesystem/process/network/PTY/UI capabilities as applicable.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 281](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.33: Same operation × validation/error result.

**ID:** `1-033` · **Legacy:** `M0.38.r02` · **Parent:** `M0.38` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Same operation × validation/error result,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.r01.
**When** выполнен ограниченный результат `M0.38.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Same operation × validation/error result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 291](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.34: Same operation × auth/CORS/Location when applicable.

**ID:** `1-034` · **Legacy:** `M0.38.r03` · **Parent:** `M0.38` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Same operation × auth/CORS/Location when applicable,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.r01.
**When** выполнен ограниченный результат `M0.38.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Same operation × auth/CORS/Location when applicable.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 292](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.35: Each fixture includes sessions/events/relations and expected order.

**ID:** `1-035` · **Legacy:** `M0.49.r02` · **Parent:** `M0.49` · **FR:** FR18, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Each fixture includes sessions/events/relations and expected order,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.49.r01.
**When** выполнен ограниченный результат `M0.49.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each fixture includes sessions/events/relations and expected order.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-016 / M0.49.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 359](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.36: Include instructions/plugin/claims/jobs where present.

**ID:** `1-036` · **Legacy:** `M0.49.r03` · **Parent:** `M0.49` · **FR:** FR18, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Include instructions/plugin/claims/jobs where present,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.49.r01.
**When** выполнен ограниченный результат `M0.49.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Include instructions/plugin/claims/jobs where present.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-016 / M0.49.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 360](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.37: Per method: unchanged fixture success.

**ID:** `1-037` · **Legacy:** `M0.53.r02` · **Parent:** `M0.53` · **FR:** FR6, FR24, FR25, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per method: unchanged fixture success,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.r01.
**When** выполнен ограниченный результат `M0.53.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per method: unchanged fixture success.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-017 / M0.53.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 374](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.38: Per method: rejection/error and ordering.

**ID:** `1-038` · **Legacy:** `M0.53.r03` · **Parent:** `M0.53` · **FR:** FR6, FR24, FR25, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per method: rejection/error and ordering,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.r01.
**When** выполнен ограниченный результат `M0.53.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per method: rejection/error and ordering.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-017 / M0.53.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 375](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.39: Per method: side effects; unavailable user plugin becomes blocker.

**ID:** `1-039` · **Legacy:** `M0.53.r04` · **Parent:** `M0.53` · **FR:** FR6, FR24, FR25, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per method: side effects; unavailable user plugin becomes blocker,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.r01.
**When** выполнен ограниченный результат `M0.53.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per method: side effects; unavailable user plugin becomes blocker.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-017 / M0.53.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 376](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.40: Reconcile all required protocol/capability cells; unsupported cells have explicit reason.

**ID:** `1-040` · **Legacy:** `M0.33.r07` · **Parent:** `M0.33` · **FR:** FR10, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile all required protocol/capability cells; unsupported cells have explicit reason,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.r02–M0.33.r06.
**When** выполнен ограниченный результат `M0.33.r07` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile all required protocol/capability cells; unsupported cells have explicit reason.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-019 / M0.33.r02, 1-020 / M0.33.r03, 1-021 / M0.33.r04, 1-022 / M0.33.r05, 1-023 / M0.33.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 267](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.41: Reconcile all routes and MIME/model-specific cases.

**ID:** `1-041` · **Legacy:** `M0.34.r05` · **Parent:** `M0.34` · **FR:** FR11, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile all routes and MIME/model-specific cases,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.34.r02–M0.34.r04.
**When** выполнен ограниченный результат `M0.34.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile all routes and MIME/model-specific cases.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-024 / M0.34.r02, 1-025 / M0.34.r03, 1-026 / M0.34.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 272](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.42: Reconcile legacy IDs separately from V2.

**ID:** `1-042` · **Legacy:** `M0.35.r06` · **Parent:** `M0.35` · **FR:** FR7, FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile legacy IDs separately from V2,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.35.r02–M0.35.r05.
**When** выполнен ограниченный результат `M0.35.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile legacy IDs separately from V2.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-027 / M0.35.r02, 1-028 / M0.35.r03, 1-029 / M0.35.r04, 1-030 / M0.35.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 278](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.43: Mark unavailable tuples and evidence-backed blockers; no silent omission.

**ID:** `1-043` · **Legacy:** `M0.36.r04` · **Parent:** `M0.36` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Mark unavailable tuples and evidence-backed blockers; no silent omission,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.r02–M0.36.r03.
**When** выполнен ограниченный результат `M0.36.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Mark unavailable tuples and evidence-backed blockers; no silent omission.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-031 / M0.36.r02, 1-032 / M0.36.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 282](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.44: Reconcile every operation; explain OpenAPI/source differences.

**ID:** `1-044` · **Legacy:** `M0.38.r04` · **Parent:** `M0.38` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile every operation; explain OpenAPI/source differences,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.r01–M0.38.r03.
**When** выполнен ограниченный результат `M0.38.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile every operation; explain OpenAPI/source differences.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 293](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.45: Privacy and dataset completeness reconciliation.

**ID:** `1-045` · **Legacy:** `M0.49.r04` · **Parent:** `M0.49` · **FR:** FR18, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Privacy and dataset completeness reconciliation,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.49.r02–M0.49.r03.
**When** выполнен ограниченный результат `M0.49.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Privacy and dataset completeness reconciliation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-035 / M0.49.r02, 1-036 / M0.49.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 361](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.46: Reconcile method count to source inventory.

**ID:** `1-046` · **Legacy:** `M0.53.r05` · **Parent:** `M0.53` · **FR:** FR6, FR24, FR25, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile method count to source inventory,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.r02–M0.53.r04.
**When** выполнен ограниченный результат `M0.53.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile method count to source inventory.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-037 / M0.53.r02, 1-038 / M0.53.r03, 1-039 / M0.53.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 377](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.47: Сверить platform/runtime applicability с M0.36 и записать неизвестные ограничения.

**ID:** `1-047` · **Legacy:** `M0.30.r04` · **Parent:** `M0.30` · **FR:** FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Сверить platform/runtime applicability с M0.36 и записать неизвестные ограничения,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.30.r01–M0.30.r03, M0.36.
**When** выполнен ограниченный результат `M0.30.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сверить platform/runtime applicability с M0.36 и записать неизвестные ограничения.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04.
**Остальные source gates:** M0.30.r01, M0.30.r02, M0.30.r03.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 188](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.48: SSE cursor/order.

**ID:** `1-048` · **Legacy:** `M0.39.r01` · **Parent:** `M0.39` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want SSE cursor/order,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.
**When** выполнен ограниченный результат `M0.39.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** SSE cursor/order.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 294](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.49: WebSocket/RPC handshake/auth.

**ID:** `1-049` · **Legacy:** `M0.40.r01` · **Parent:** `M0.40` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want WebSocket/RPC handshake/auth,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.
**When** выполнен ограниченный результат `M0.40.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** WebSocket/RPC handshake/auth.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 300](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.50: Form create/recipient state.

**ID:** `1-050` · **Legacy:** `M0.41.r01` · **Parent:** `M0.41` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Form create/recipient state,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.
**When** выполнен ограниченный результат `M0.41.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Form create/recipient state.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 305](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.51: Ordinary PTY create/read/write/resize/exit.

**ID:** `1-051` · **Legacy:** `M0.42.r01` · **Parent:** `M0.42` · **FR:** FR16, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Ordinary PTY create/read/write/resize/exit,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.
**When** выполнен ограниченный результат `M0.42.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Ordinary PTY create/read/write/resize/exit.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 310](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.52: ACP consumer handshake/prompt/cancel.

**ID:** `1-052` · **Legacy:** `M0.43.r05` · **Parent:** `M0.43` · **FR:** FR1, FR8, FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want ACP consumer handshake/prompt/cancel,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.
**When** выполнен ограниченный результат `M0.43.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** ACP consumer handshake/prompt/cancel.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 318](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.53: Each supported import/export format on copy.

**ID:** `1-053` · **Legacy:** `M0.50.r01` · **Parent:** `M0.50` · **FR:** FR18, FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Each supported import/export format on copy,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.49.
**When** выполнен ограниченный результат `M0.50.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each supported import/export format on copy.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-016 / M0.49.r01, 1-035 / M0.49.r02, 1-036 / M0.49.r03, 1-045 / M0.49.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 362](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.54: Stop source writer and take WAL-consistent backup.

**ID:** `1-054` · **Legacy:** `M0.51.r01` · **Parent:** `M0.51` · **FR:** FR18, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Stop source writer and take WAL-consistent backup,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.49.
**When** выполнен ограниченный результат `M0.51.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stop source writer and take WAL-consistent backup.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-016 / M0.49.r01, 1-035 / M0.49.r02, 1-036 / M0.49.r03, 1-045 / M0.49.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 366](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.55: Seed documented TS writes on fixture.

**ID:** `1-055` · **Legacy:** `M0.52.r01` · **Parent:** `M0.52` · **FR:** FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Seed documented TS writes on fixture,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.49.
**When** выполнен ограниченный результат `M0.52.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Seed documented TS writes on fixture.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-016 / M0.49.r01, 1-035 / M0.49.r02, 1-036 / M0.49.r03, 1-045 / M0.49.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 369](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.56: Pin prior dev plugin package/entrypoints.

**ID:** `1-056` · **Legacy:** `M0.54.r01` · **Parent:** `M0.54` · **FR:** FR7, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Pin prior dev plugin package/entrypoints,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.35.
**When** выполнен ограниченный результат `M0.54.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Pin prior dev plugin package/entrypoints.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-013 / M0.35.r01, 1-027 / M0.35.r02, 1-028 / M0.35.r03, 1-029 / M0.35.r04, 1-030 / M0.35.r05, 1-042 / M0.35.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 378](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.57: Instance setup and selection.

**ID:** `1-057` · **Legacy:** `M0.55.r01` · **Parent:** `M0.55` · **FR:** FR6, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Instance setup and selection,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.
**When** выполнен ограниченный результат `M0.55.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Instance setup and selection.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-017 / M0.53.r01, 1-037 / M0.53.r02, 1-038 / M0.53.r03, 1-039 / M0.53.r04, 1-046 / M0.53.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 382](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.58: Reentrant SDK callback.

**ID:** `1-058` · **Legacy:** `M0.55.r04` · **Parent:** `M0.55` · **FR:** FR6, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reentrant SDK callback,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.
**When** выполнен ограниченный результат `M0.55.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reentrant SDK callback.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-017 / M0.53.r01, 1-037 / M0.53.r02, 1-038 / M0.53.r03, 1-039 / M0.53.r04, 1-046 / M0.53.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 385](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.59: Promise embedded app entrypoint.

**ID:** `1-059` · **Legacy:** `M0.56.r01` · **Parent:** `M0.56` · **FR:** FR8, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Promise embedded app entrypoint,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.
**When** выполнен ограниченный результат `M0.56.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Promise embedded app entrypoint.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-017 / M0.53.r01, 1-037 / M0.53.r02, 1-038 / M0.53.r03, 1-039 / M0.53.r04, 1-046 / M0.53.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 388](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.60: Allowed filesystem root success.

**ID:** `1-060` · **Legacy:** `M0.57.r01` · **Parent:** `M0.57` · **FR:** FR13, FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Allowed filesystem root success,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.
**When** выполнен ограниченный результат `M0.57.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Allowed filesystem root success.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 392](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.61: Controlled endpoint allowed.

**ID:** `1-061` · **Legacy:** `M0.58.r01` · **Parent:** `M0.58` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Controlled endpoint allowed,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.
**When** выполнен ограниченный результат `M0.58.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Controlled endpoint allowed.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 398](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.62: Goal completion public status/instructions.

**ID:** `1-062` · **Legacy:** `M0.59.r01` · **Parent:** `M0.59` · **FR:** FR20, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Goal completion public status/instructions,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.
**When** выполнен ограниченный результат `M0.59.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Goal completion public status/instructions.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-017 / M0.53.r01, 1-037 / M0.53.r02, 1-038 / M0.53.r03, 1-039 / M0.53.r04, 1-046 / M0.53.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 402](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.63: Fixed-input latency/throughput baseline.

**ID:** `1-063` · **Legacy:** `M0.61.r01` · **Parent:** `M0.61` · **FR:** FR22, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Fixed-input latency/throughput baseline,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.
**When** выполнен ограниченный результат `M0.61.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Fixed-input latency/throughput baseline.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 409](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.64: Clean install/start on each supported tuple.

**ID:** `1-064` · **Legacy:** `M0.63.r01` · **Parent:** `M0.63` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Clean install/start on each supported tuple,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.
**When** выполнен ограниченный результат `M0.63.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Clean install/start on each supported tuple.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 415](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.65: Закрыть completeness только после машинно проверяемой сверки всех cells.

**ID:** `1-065` · **Legacy:** `M0.30.r05` · **Parent:** `M0.30` · **FR:** FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Закрыть completeness только после машинно проверяемой сверки всех cells,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.30.r01–M0.30.r04.
**When** выполнен ограниченный результат `M0.30.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Закрыть completeness только после машинно проверяемой сверки всех cells.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-047 / M0.30.r04.
**Остальные source gates:** M0.30.r01, M0.30.r02, M0.30.r03.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 189](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.66: Resolve each of 4,773 unresolved capability records into stable IDs.

**ID:** `1-066` · **Legacy:** `M0.37.r01` · **Parent:** `M0.37` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Resolve each of 4,773 unresolved capability records into stable IDs,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31–36.
**When** выполнен ограниченный результат `M0.37.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Resolve each of 4,773 unresolved capability records into stable IDs.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-002 / M0.32.r02.GAP-ADC, 1-005 / M0.32.r02.GAP-EXTERNAL, 1-003 / M0.32.r02.GAP-IAM, 1-004 / M0.32.r02.GAP-LOCAL, 1-001 / M0.32.r02.direct-auth-resolution, 1-006 / M0.32.r03, 1-007 / M0.32.r04, 1-008 / M0.32.r05, 1-009 / M0.32.r06, 1-010 / M0.32.r07, 1-011 / M0.33.r01, 1-019 / M0.33.r02, 1-020 / M0.33.r03, 1-021 / M0.33.r04, 1-022 / M0.33.r05, 1-023 / M0.33.r06, 1-040 / M0.33.r07, 1-012 / M0.34.r01, 1-024 / M0.34.r02, 1-025 / M0.34.r03, 1-026 / M0.34.r04, 1-041 / M0.34.r05, 1-013 / M0.35.r01, 1-027 / M0.35.r02, 1-028 / M0.35.r03, 1-029 / M0.35.r04, 1-030 / M0.35.r05, 1-042 / M0.35.r06, 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04.
**Остальные source gates:** M0.31.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 283](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.67: Replay then live event boundary.

**ID:** `1-067` · **Legacy:** `M0.39.r02` · **Parent:** `M0.39` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Replay then live event boundary,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.39.r01.
**When** выполнен ограниченный результат `M0.39.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Replay then live event boundary.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-048 / M0.39.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 295](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.68: Unicode/framing.

**ID:** `1-068` · **Legacy:** `M0.39.r03` · **Parent:** `M0.39` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Unicode/framing,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.39.r01.
**When** выполнен ограниченный результат `M0.39.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Unicode/framing.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-048 / M0.39.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 296](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.69: Request/correlation/success.

**ID:** `1-069` · **Legacy:** `M0.40.r02` · **Parent:** `M0.40` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Request/correlation/success,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.40.r01.
**When** выполнен ограниченный результат `M0.40.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Request/correlation/success.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-049 / M0.40.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 301](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.70: Valid answer/result.

**ID:** `1-070` · **Legacy:** `M0.41.r02` · **Parent:** `M0.41` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Valid answer/result,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41.r01.
**When** выполнен ограниченный результат `M0.41.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Valid answer/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-050 / M0.41.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 306](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.71: Rejected answer.

**ID:** `1-071` · **Legacy:** `M0.41.r03` · **Parent:** `M0.41` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Rejected answer,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41.r01.
**When** выполнен ограниченный результат `M0.41.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Rejected answer.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-050 / M0.41.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 307](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.72: Cancel and disappearance of consumer.

**ID:** `1-072` · **Legacy:** `M0.41.r04` · **Parent:** `M0.41` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Cancel and disappearance of consumer,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41.r01.
**When** выполнен ограниченный результат `M0.41.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancel and disappearance of consumer.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-050 / M0.41.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 308](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.73: Persistent PTY create/attach/detach.

**ID:** `1-073` · **Legacy:** `M0.42.r02` · **Parent:** `M0.42` · **FR:** FR16, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Persistent PTY create/attach/detach,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.42.r01.
**When** выполнен ограниченный результат `M0.42.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Persistent PTY create/attach/detach.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-051 / M0.42.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 311](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.74: Unknown version refusal.

**ID:** `1-074` · **Legacy:** `M0.50.r02` · **Parent:** `M0.50` · **FR:** FR18, FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Unknown version refusal,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.50.r01.
**When** выполнен ограниченный результат `M0.50.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Unknown version refusal.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-053 / M0.50.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 363](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.75: Corrupt/truncated input refusal.

**ID:** `1-075` · **Legacy:** `M0.50.r03` · **Parent:** `M0.50` · **FR:** FR18, FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Corrupt/truncated input refusal,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.50.r01.
**When** выполнен ограниченный результат `M0.50.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Corrupt/truncated input refusal.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-053 / M0.50.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 364](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.76: Open backup and check integrity.

**ID:** `1-076` · **Legacy:** `M0.51.r02` · **Parent:** `M0.51` · **FR:** FR18, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Open backup and check integrity,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.51.r01.
**When** выполнен ограниченный результат `M0.51.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Open backup and check integrity.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-054 / M0.51.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 367](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.77: Freeze expected confirmed-write set.

**ID:** `1-077` · **Legacy:** `M0.52.r02` · **Parent:** `M0.52` · **FR:** FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Freeze expected confirmed-write set,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.52.r01.
**When** выполнен ограниченный результат `M0.52.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Freeze expected confirmed-write set.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-055 / M0.52.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 370](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.78: Per legacy hook/option/tool fixture behavior.

**ID:** `1-078` · **Legacy:** `M0.54.r02` · **Parent:** `M0.54` · **FR:** FR7, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per legacy hook/option/tool fixture behavior,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.54.r01.
**When** выполнен ограниченный результат `M0.54.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per legacy hook/option/tool fixture behavior.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-056 / M0.54.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 379](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.79: Legacy auth/shell/SDK/TUI flows.

**ID:** `1-079` · **Legacy:** `M0.54.r03` · **Parent:** `M0.54` · **FR:** FR7, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Legacy auth/shell/SDK/TUI flows,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.54.r01.
**When** выполнен ограниченный результат `M0.54.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Legacy auth/shell/SDK/TUI flows.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-056 / M0.54.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 380](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.80: Scope isolation/cache key.

**ID:** `1-080` · **Legacy:** `M0.55.r02` · **Parent:** `M0.55` · **FR:** FR6, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Scope isolation/cache key,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.55.r01.
**When** выполнен ограниченный результат `M0.55.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Scope isolation/cache key.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-057 / M0.55.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 383](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.81: Reload/dispose/finalizers.

**ID:** `1-081` · **Legacy:** `M0.55.r03` · **Parent:** `M0.55` · **FR:** FR6, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reload/dispose/finalizers,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.55.r01.
**When** выполнен ограниченный результат `M0.55.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reload/dispose/finalizers.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-057 / M0.55.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 384](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.82: Durable storage read/write/restart.

**ID:** `1-082` · **Legacy:** `M0.55.r05` · **Parent:** `M0.55` · **FR:** FR6, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Durable storage read/write/restart,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.55.r01.
**When** выполнен ограниченный результат `M0.55.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Durable storage read/write/restart.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-057 / M0.55.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 386](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.83: RPC calls and cleanup.

**ID:** `1-083` · **Legacy:** `M0.55.r06` · **Parent:** `M0.55` · **FR:** FR6, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want RPC calls and cleanup,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.55.r01.
**When** выполнен ограниченный результат `M0.55.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** RPC calls and cleanup.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-057 / M0.55.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 387](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.84: Effect embedded app entrypoint.

**ID:** `1-084` · **Legacy:** `M0.56.r02` · **Parent:** `M0.56` · **FR:** FR8, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Effect embedded app entrypoint,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.56.r01.
**When** выполнен ограниченный результат `M0.56.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Effect embedded app entrypoint.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-059 / M0.56.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 389](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.85: Traversal/symlink escape denied without effect.

**ID:** `1-085` · **Legacy:** `M0.57.r02` · **Parent:** `M0.57` · **FR:** FR13, FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Traversal/symlink escape denied without effect,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.r01.
**When** выполнен ограниченный результат `M0.57.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Traversal/symlink escape denied without effect.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-060 / M0.57.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 393](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.86: cwd and external path boundary.

**ID:** `1-086` · **Legacy:** `M0.57.r03` · **Parent:** `M0.57` · **FR:** FR13, FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want cwd and external path boundary,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.r01.
**When** выполнен ограниченный результат `M0.57.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** cwd and external path boundary.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-060 / M0.57.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 394](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.87: Env and credential exposure.

**ID:** `1-087` · **Legacy:** `M0.57.r04` · **Parent:** `M0.57` · **FR:** FR13, FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Env and credential exposure,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.r01.
**When** выполнен ограниченный результат `M0.57.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Env and credential exposure.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-060 / M0.57.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 395](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.88: Output bounds.

**ID:** `1-088` · **Legacy:** `M0.57.r05` · **Parent:** `M0.57` · **FR:** FR13, FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Output bounds,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.r01.
**When** выполнен ограниченный результат `M0.57.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Output bounds.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-060 / M0.57.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 396](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.89: Owned process cleanup.

**ID:** `1-089` · **Legacy:** `M0.57.r06` · **Parent:** `M0.57` · **FR:** FR13, FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Owned process cleanup,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.r01.
**When** выполнен ограниченный результат `M0.57.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Owned process cleanup.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-060 / M0.57.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 397](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.90: Blocked destination denied.

**ID:** `1-090` · **Legacy:** `M0.58.r02` · **Parent:** `M0.58` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Blocked destination denied,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.r01.
**When** выполнен ограниченный результат `M0.58.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Blocked destination denied.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-061 / M0.58.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 399](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.91: Relay authorization and cancel cleanup.

**ID:** `1-091` · **Legacy:** `M0.58.r04` · **Parent:** `M0.58` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Relay authorization and cancel cleanup,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.r01.
**When** выполнен ограниченный результат `M0.58.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Relay authorization and cancel cleanup.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-061 / M0.58.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 401](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.92: Sandbox-blocked public status.

**ID:** `1-092` · **Legacy:** `M0.59.r02` · **Parent:** `M0.59` · **FR:** FR20, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Sandbox-blocked public status,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.59.r01.
**When** выполнен ограниченный результат `M0.59.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Sandbox-blocked public status.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-062 / M0.59.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 403](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.93: Cancellation/recovery baseline.

**ID:** `1-093` · **Legacy:** `M0.61.r02` · **Parent:** `M0.61` · **FR:** FR22, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Cancellation/recovery baseline,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.61.r01.
**When** выполнен ограниченный результат `M0.61.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancellation/recovery baseline.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-063 / M0.61.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 410](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.94: Memory/CPU method and measurements.

**ID:** `1-094` · **Legacy:** `M0.61.r03` · **Parent:** `M0.61` · **FR:** FR22, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Memory/CPU method and measurements,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.61.r01.
**When** выполнен ограниченный результат `M0.61.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Memory/CPU method and measurements.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-063 / M0.61.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 411](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.95: Update success and failure recovery.

**ID:** `1-095` · **Legacy:** `M0.63.r02` · **Parent:** `M0.63` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Update success and failure recovery,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.63.r01.
**When** выполнен ограниченный результат `M0.63.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Update success and failure recovery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-064 / M0.63.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 416](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.96: Stop/uninstall and user data preservation.

**ID:** `1-096` · **Legacy:** `M0.63.r03` · **Parent:** `M0.63` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Stop/uninstall and user data preservation,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.63.r01.
**When** выполнен ограниченный результат `M0.63.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stop/uninstall and user data preservation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-064 / M0.63.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 417](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.97: Assign operation, current/target owner and phase to each ID.

**ID:** `1-097` · **Legacy:** `M0.37.r02` · **Parent:** `M0.37` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Assign operation, current/target owner and phase to each ID,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.37.r01.
**When** выполнен ограниченный результат `M0.37.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Assign operation, current/target owner and phase to each ID.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-066 / M0.37.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 284](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.98: Disconnect/reconnect.

**ID:** `1-098` · **Legacy:** `M0.39.r04` · **Parent:** `M0.39` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Disconnect/reconnect,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.39.r02.
**When** выполнен ограниченный результат `M0.39.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Disconnect/reconnect.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-067 / M0.39.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 297](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.99: Error/unknown request.

**ID:** `1-099` · **Legacy:** `M0.40.r03` · **Parent:** `M0.40` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Error/unknown request,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.40.r02.
**When** выполнен ограниченный результат `M0.40.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Error/unknown request.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-069 / M0.40.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 302](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.100: Pending request on disconnect.

**ID:** `1-100` · **Legacy:** `M0.40.r04` · **Parent:** `M0.40` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Pending request on disconnect,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.40.r02.
**When** выполнен ограниченный результат `M0.40.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Pending request on disconnect.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-069 / M0.40.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 303](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.101: Resulting durable history/state.

**ID:** `1-101` · **Legacy:** `M0.41.r05` · **Parent:** `M0.41` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Resulting durable history/state,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41.r02–M0.41.r04.
**When** выполнен ограниченный результат `M0.41.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Resulting durable history/state.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-070 / M0.41.r02, 1-071 / M0.41.r03, 1-072 / M0.41.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 309](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.102: Reconnect/restart/retention/exit.

**ID:** `1-102` · **Legacy:** `M0.42.r03` · **Parent:** `M0.42` · **FR:** FR16, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconnect/restart/retention/exit,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.42.r02.
**When** выполнен ограниченный результат `M0.42.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconnect/restart/retention/exit.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-073 / M0.42.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 312](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.103: Verify source copy unchanged and exact public error.

**ID:** `1-103` · **Legacy:** `M0.50.r04` · **Parent:** `M0.50` · **FR:** FR18, FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Verify source copy unchanged and exact public error,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.50.r02–M0.50.r03.
**When** выполнен ограниченный результат `M0.50.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Verify source copy unchanged and exact public error.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-074 / M0.50.r02, 1-075 / M0.50.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 365](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.104: Compare IDs/relationships/event order.

**ID:** `1-104` · **Legacy:** `M0.51.r03` · **Parent:** `M0.51` · **FR:** FR18, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Compare IDs/relationships/event order,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.51.r02.
**When** выполнен ограниченный результат `M0.51.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Compare IDs/relationships/event order.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-076 / M0.51.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 368](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.105: Verify TS import contract after round-trip on copy.

**ID:** `1-105` · **Legacy:** `M0.52.r03` · **Parent:** `M0.52` · **FR:** FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Verify TS import contract after round-trip on copy,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.52.r02.
**When** выполнен ограниченный результат `M0.52.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Verify TS import contract after round-trip on copy.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-077 / M0.52.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 371](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.106: Errors, order, dispose and corpus reconciliation.

**ID:** `1-106` · **Legacy:** `M0.54.r04` · **Parent:** `M0.54` · **FR:** FR7, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Errors, order, dispose and corpus reconciliation,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.54.r02–M0.54.r03.
**When** выполнен ограниченный результат `M0.54.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Errors, order, dispose and corpus reconciliation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-078 / M0.54.r02, 1-079 / M0.54.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 381](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.107: Record unsupported runtime limits and reconcile.

**ID:** `1-107` · **Legacy:** `M0.56.r04` · **Parent:** `M0.56` · **FR:** FR8, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Record unsupported runtime limits and reconcile,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.56.r01–M0.56.r03.
**When** выполнен ограниченный результат `M0.56.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Record unsupported runtime limits and reconcile.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-059 / M0.56.r01, 1-084 / M0.56.r02, 1-018 / M0.56.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 391](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.108: Proxy cannot bypass restriction.

**ID:** `1-108` · **Legacy:** `M0.58.r03` · **Parent:** `M0.58` · **FR:** FR14, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Proxy cannot bypass restriction,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.r02.
**When** выполнен ограниченный результат `M0.58.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Proxy cannot bypass restriction.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-090 / M0.58.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 400](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.109: Verify no unbounded scheduler claim.

**ID:** `1-109` · **Legacy:** `M0.59.r03` · **Parent:** `M0.59` · **FR:** FR20, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Verify no unbounded scheduler claim,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.59.r01–M0.59.r02.
**When** выполнен ограниченный результат `M0.59.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Verify no unbounded scheduler claim.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-062 / M0.59.r01, 1-092 / M0.59.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 404](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.110: Freeze repeat count/environment/variance.

**ID:** `1-110` · **Legacy:** `M0.61.r04` · **Parent:** `M0.61` · **FR:** FR22, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Freeze repeat count/environment/variance,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.61.r01–M0.61.r03.
**When** выполнен ограниченный результат `M0.61.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Freeze repeat count/environment/variance.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-063 / M0.61.r01, 1-093 / M0.61.r02, 1-094 / M0.61.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 412](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.111: Rollback on isolated installation.

**ID:** `1-111` · **Legacy:** `M0.63.r04` · **Parent:** `M0.63` · **FR:** FR21, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Rollback on isolated installation,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.63.r02–M0.63.r03.
**When** выполнен ограниченный результат `M0.63.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Rollback on isolated installation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-095 / M0.63.r02, 1-096 / M0.63.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 418](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.112: Attach public scenario or explicit blocker to each ID.

**ID:** `1-112` · **Legacy:** `M0.37.r03` · **Parent:** `M0.37` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Attach public scenario or explicit blocker to each ID,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.37.r02.
**When** выполнен ограниченный результат `M0.37.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Attach public scenario or explicit blocker to each ID.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-097 / M0.37.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 285](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.113: Cancel/backpressure.

**ID:** `1-113` · **Legacy:** `M0.39.r05` · **Parent:** `M0.39` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Cancel/backpressure,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.39.r04.
**When** выполнен ограниченный результат `M0.39.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancel/backpressure.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-098 / M0.39.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 298](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.114: Close and reconnect.

**ID:** `1-114` · **Legacy:** `M0.40.r05` · **Parent:** `M0.40` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Close and reconnect,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.40.r04.
**When** выполнен ограниченный результат `M0.40.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Close and reconnect.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-100 / M0.40.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 304](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.115: Reconcile cleanup and distinguish lifecycle contracts.

**ID:** `1-115` · **Legacy:** `M0.42.r04` · **Parent:** `M0.42` · **FR:** FR16, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile cleanup and distinguish lifecycle contracts,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.42.r01–M0.42.r03.
**When** выполнен ограниченный результат `M0.42.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile cleanup and distinguish lifecycle contracts.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-051 / M0.42.r01, 1-073 / M0.42.r02, 1-102 / M0.42.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 313](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.116: Reconcile missing writes; Rust reverse export remains M7.

**ID:** `1-116` · **Legacy:** `M0.52.r04` · **Parent:** `M0.52` · **FR:** FR19, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile missing writes; Rust reverse export remains M7,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.52.r03.
**When** выполнен ограниченный результат `M0.52.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile missing writes; Rust reverse export remains M7.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-105 / M0.52.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 372](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.117: Controlled Telegram notification delivery.

**ID:** `1-117` · **Legacy:** `M0.60.r01` · **Parent:** `M0.60` · **FR:** FR20, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Controlled Telegram notification delivery,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.
**When** выполнен ограниченный результат `M0.60.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Controlled Telegram notification delivery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-061 / M0.58.r01, 1-090 / M0.58.r02, 1-108 / M0.58.r03, 1-091 / M0.58.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 405](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.118: Predeclare numerical gate for each M0.61 metric.

**ID:** `1-118` · **Legacy:** `M0.62.r01` · **Parent:** `M0.62` · **FR:** FR22, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Predeclare numerical gate for each M0.61 metric,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.61.
**When** выполнен ограниченный результат `M0.62.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Predeclare numerical gate for each M0.61 metric.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-063 / M0.61.r01, 1-093 / M0.61.r02, 1-094 / M0.61.r03, 1-110 / M0.61.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 413](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.119: Independent count/content reconciliation of enumeration.

**ID:** `1-119` · **Legacy:** `M0.37.r04` · **Parent:** `M0.37` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Independent count/content reconciliation of enumeration,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.37.r01–M0.37.r03.
**When** выполнен ограниченный результат `M0.37.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Independent count/content reconciliation of enumeration.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-066 / M0.37.r01, 1-097 / M0.37.r02, 1-112 / M0.37.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 286](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.120: Reconcile IDs and prove no hidden retry.

**ID:** `1-120` · **Legacy:** `M0.39.r06` · **Parent:** `M0.39` · **FR:** FR15, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile IDs and prove no hidden retry,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.39.r01–M0.39.r05.
**When** выполнен ограниченный результат `M0.39.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile IDs and prove no hidden retry.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-048 / M0.39.r01, 1-067 / M0.39.r02, 1-068 / M0.39.r03, 1-098 / M0.39.r04, 1-113 / M0.39.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 299](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.121: Delivery failure/error semantics.

**ID:** `1-121` · **Legacy:** `M0.60.r02` · **Parent:** `M0.60` · **FR:** FR20, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Delivery failure/error semantics,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.60.r01.
**When** выполнен ограниченный результат `M0.60.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Delivery failure/error semantics.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-117 / M0.60.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 406](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.122: Per-destination proxy selection.

**ID:** `1-122` · **Legacy:** `M0.60.r03` · **Parent:** `M0.60` · **FR:** FR20, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per-destination proxy selection,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.60.r01.
**When** выполнен ограниченный результат `M0.60.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per-destination proxy selection.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-117 / M0.60.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 407](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.123: Сопоставить gate с принятыми повторными измерениями M0.61; новые Original-измерения только для недостающей метрики/среды/числа повторов.

**ID:** `1-123` · **Legacy:** `M0.62.r02` · **Parent:** `M0.62` · **FR:** FR22, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Сопоставить gate с принятыми повторными измерениями M0.61; новые Original-измерения только для недостающей метрики/среды/числа повторов,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.62.r01.
**When** выполнен ограниченный результат `M0.62.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сопоставить gate с принятыми повторными измерениями M0.61; новые Original-измерения только для недостающей метрики/среды/числа повторов.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-118 / M0.62.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 414](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.124: Existing web consumer executes one real public operation/stream.

**ID:** `1-124` · **Legacy:** `M0.43.r01` · **Parent:** `M0.43` · **FR:** FR1, FR8, FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Existing web consumer executes one real public operation/stream,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38–39.
**When** выполнен ограниченный результат `M0.43.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing web consumer executes one real public operation/stream.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04, 1-048 / M0.39.r01, 1-067 / M0.39.r02, 1-068 / M0.39.r03, 1-098 / M0.39.r04, 1-113 / M0.39.r05, 1-120 / M0.39.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 314](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.125: Production TUI executes session/render/action flow.

**ID:** `1-125` · **Legacy:** `M0.43.r02` · **Parent:** `M0.43` · **FR:** FR1, FR8, FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Production TUI executes session/render/action flow,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38–39.
**When** выполнен ограниченный результат `M0.43.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Production TUI executes session/render/action flow.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04, 1-048 / M0.39.r01, 1-067 / M0.39.r02, 1-068 / M0.39.r03, 1-098 / M0.39.r04, 1-113 / M0.39.r05, 1-120 / M0.39.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 315](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.126: Desktop lifecycle/public calls.

**ID:** `1-126` · **Legacy:** `M0.43.r03` · **Parent:** `M0.43` · **FR:** FR1, FR8, FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Desktop lifecycle/public calls,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38–40.
**When** выполнен ограниченный результат `M0.43.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Desktop lifecycle/public calls.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04, 1-048 / M0.39.r01, 1-067 / M0.39.r02, 1-068 / M0.39.r03, 1-098 / M0.39.r04, 1-113 / M0.39.r05, 1-120 / M0.39.r06, 1-049 / M0.40.r01, 1-069 / M0.40.r02, 1-099 / M0.40.r03, 1-100 / M0.40.r04, 1-114 / M0.40.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 316](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.127: Promise and Effect SDK public flows, separately.

**ID:** `1-127` · **Legacy:** `M0.43.r04` · **Parent:** `M0.43` · **FR:** FR1, FR8, FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Promise and Effect SDK public flows, separately,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38–40.
**When** выполнен ограниченный результат `M0.43.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Promise and Effect SDK public flows, separately.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04, 1-048 / M0.39.r01, 1-067 / M0.39.r02, 1-068 / M0.39.r03, 1-098 / M0.39.r04, 1-113 / M0.39.r05, 1-120 / M0.39.r06, 1-049 / M0.40.r01, 1-069 / M0.40.r02, 1-099 / M0.40.r03, 1-100 / M0.40.r04, 1-114 / M0.40.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 317](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.128: Enqueue is durable before wake.

**ID:** `1-128` · **Legacy:** `M0.44.r01` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Enqueue is durable before wake,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38–39.
**When** выполнен ограниченный результат `M0.44.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Enqueue is durable before wake.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04, 1-048 / M0.39.r01, 1-067 / M0.39.r02, 1-068 / M0.39.r03, 1-098 / M0.39.r04, 1-113 / M0.39.r05, 1-120 / M0.39.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 320](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.129: Redaction and cleanup.

**ID:** `1-129` · **Legacy:** `M0.60.r04` · **Parent:** `M0.60` · **FR:** FR20, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Redaction and cleanup,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.60.r01–M0.60.r03.
**When** выполнен ограниченный результат `M0.60.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Redaction and cleanup.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-117 / M0.60.r01, 1-121 / M0.60.r02, 1-122 / M0.60.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 408](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.130: Reconcile consumer call inventories; declarations alone fail acceptance.

**ID:** `1-130` · **Legacy:** `M0.43.r06` · **Parent:** `M0.43` · **FR:** FR1, FR8, FR17, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile consumer call inventories; declarations alone fail acceptance,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.43.r01–M0.43.r05.
**When** выполнен ограниченный результат `M0.43.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile consumer call inventories; declarations alone fail acceptance.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-124 / M0.43.r01, 1-125 / M0.43.r02, 1-126 / M0.43.r03, 1-127 / M0.43.r04, 1-052 / M0.43.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 319](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.131: Delivery consumes inbox and inserts message atomically.

**ID:** `1-131` · **Legacy:** `M0.44.r02` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Delivery consumes inbox and inserts message atomically,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.r01.
**When** выполнен ограниченный результат `M0.44.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Delivery consumes inbox and inserts message atomically.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 321](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.132: resume:false admits without execution.

**ID:** `1-132` · **Legacy:** `M0.44.r03` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want resume:false admits without execution,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.r01.
**When** выполнен ограниченный результат `M0.44.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** resume:false admits without execution.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 322](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.133: Pending/delivered user and synthetic duplicate: first admission wins.

**ID:** `1-133` · **Legacy:** `M0.44.r04` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Pending/delivered user and synthetic duplicate: first admission wins,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.r01.
**When** выполнен ограниченный результат `M0.44.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Pending/delivered user and synthetic duplicate: first admission wins.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 323](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.134: Cancel/update before delivery.

**ID:** `1-134` · **Legacy:** `M0.44.r06` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Cancel/update before delivery,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.r01.
**When** выполнен ограниченный результат `M0.44.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancel/update before delivery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 325](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.135: Safe/idle queue-steer order and compaction-before-move.

**ID:** `1-135` · **Legacy:** `M0.44.r07` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Safe/idle queue-steer order and compaction-before-move,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.r01.
**When** выполнен ограниченный результат `M0.44.r07` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Safe/idle queue-steer order and compaction-before-move.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 326](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.136: Cross-session/type ID conflict.

**ID:** `1-136` · **Legacy:** `M0.44.r05` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Cross-session/type ID conflict,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.r04.
**When** выполнен ограниченный результат `M0.44.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cross-session/type ID conflict.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-133 / M0.44.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 324](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.137: Reconcile durable state and first-admission clauses.

**ID:** `1-137` · **Legacy:** `M0.44.r08` · **Parent:** `M0.44` · **FR:** FR2, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile durable state and first-admission clauses,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.r01–M0.44.r07.
**When** выполнен ограниченный результат `M0.44.r08` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile durable state and first-admission clauses.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01, 1-131 / M0.44.r02, 1-132 / M0.44.r03, 1-133 / M0.44.r04, 1-136 / M0.44.r05, 1-134 / M0.44.r06, 1-135 / M0.44.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 327](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.138: One stream per physical attempt and logical Step record.

**ID:** `1-138` · **Legacy:** `M0.45.r01` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want One stream per physical attempt and logical Step record,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.
**When** выполнен ограниченный результат `M0.45.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One stream per physical attempt and logical Step record.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01, 1-131 / M0.44.r02, 1-132 / M0.44.r03, 1-133 / M0.44.r04, 1-136 / M0.44.r05, 1-134 / M0.44.r06, 1-135 / M0.44.r07, 1-137 / M0.44.r08.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 328](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.139: Built-in/discovery/guidance/entry assembly.

**ID:** `1-139` · **Legacy:** `M0.46.r01` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Built-in/discovery/guidance/entry assembly,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.
**When** выполнен ограниченный результат `M0.46.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Built-in/discovery/guidance/entry assembly.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01, 1-131 / M0.44.r02, 1-132 / M0.44.r03, 1-133 / M0.44.r04, 1-136 / M0.44.r05, 1-134 / M0.44.r06, 1-135 / M0.44.r07, 1-137 / M0.44.r08.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 337](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.140: Move control pending/conflict/result.

**ID:** `1-140` · **Legacy:** `M0.48.r01` · **Parent:** `M0.48` · **FR:** FR2, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Move control pending/conflict/result,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.
**When** выполнен ограниченный результат `M0.48.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Move control pending/conflict/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01, 1-131 / M0.44.r02, 1-132 / M0.44.r03, 1-133 / M0.44.r04, 1-136 / M0.44.r05, 1-134 / M0.44.r06, 1-135 / M0.44.r07, 1-137 / M0.44.r08.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 352](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.141: Background job start/progress/finish.

**ID:** `1-141` · **Legacy:** `M0.48.r04` · **Parent:** `M0.48` · **FR:** FR2, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Background job start/progress/finish,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.44.
**When** выполнен ограниченный результат `M0.48.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Background job start/progress/finish.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-128 / M0.44.r01, 1-131 / M0.44.r02, 1-132 / M0.44.r03, 1-133 / M0.44.r04, 1-136 / M0.44.r05, 1-134 / M0.44.r06, 1-135 / M0.44.r07, 1-137 / M0.44.r08.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 355](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.142: Pre-output retry does not spend another Step.

**ID:** `1-142` · **Legacy:** `M0.45.r02` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Pre-output retry does not spend another Step,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r01.
**When** выполнен ограниченный результат `M0.45.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Pre-output retry does not spend another Step.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-138 / M0.45.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 329](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.143: Continuation reloads projected history.

**ID:** `1-143` · **Legacy:** `M0.45.r03` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Continuation reloads projected history,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r01.
**When** выполнен ограниченный результат `M0.45.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Continuation reloads projected history.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-138 / M0.45.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 330](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.144: User interruption and terminal state.

**ID:** `1-144` · **Legacy:** `M0.45.r06` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want User interruption and terminal state,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r01.
**When** выполнен ограниченный результат `M0.45.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** User interruption and terminal state.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-138 / M0.45.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 333](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.145: Claim release on completion/failure/user interrupt.

**ID:** `1-145` · **Legacy:** `M0.45.r07` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Claim release on completion/failure/user interrupt,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r01.
**When** выполнен ограниченный результат `M0.45.r07` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Claim release on completion/failure/user interrupt.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-138 / M0.45.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 334](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.146: Blob storage/content hash and initial values.

**ID:** `1-146` · **Legacy:** `M0.46.r02` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Blob storage/content hash and initial values,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.r01.
**When** выполнен ограниченный результат `M0.46.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Blob storage/content hash and initial values.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-139 / M0.46.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 338](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.147: Job cancel.

**ID:** `1-147` · **Legacy:** `M0.48.r05` · **Parent:** `M0.48` · **FR:** FR2, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Job cancel,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.48.r04.
**When** выполнен ограниченный результат `M0.48.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Job cancel.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-141 / M0.48.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 356](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.148: Incomplete stream continuation accounting.

**ID:** `1-148` · **Legacy:** `M0.45.r04` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Incomplete stream continuation accounting,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r03.
**When** выполнен ограниченный результат `M0.45.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Incomplete stream continuation accounting.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-143 / M0.45.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 331](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.149: One context rejection retry/checkpoint.

**ID:** `1-149` · **Legacy:** `M0.45.r05` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want One context rejection retry/checkpoint,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r03.
**When** выполнен ограниченный результат `M0.45.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One context rejection retry/checkpoint.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-143 / M0.45.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 332](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.150: Claim retained on shutdown/death and attempt limit after recovery.

**ID:** `1-150` · **Legacy:** `M0.45.r08` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Claim retained on shutdown/death and attempt limit after recovery,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r07.
**When** выполнен ограниченный результат `M0.45.r08` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Claim retained on shutdown/death and attempt limit after recovery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-145 / M0.45.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 335](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.151: Chronological changed-source update.

**ID:** `1-151` · **Legacy:** `M0.46.r03` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Chronological changed-source update,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.r02.
**When** выполнен ограниченный результат `M0.46.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Chronological changed-source update.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-146 / M0.46.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 339](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.152: Unavailable source behavior.

**ID:** `1-152` · **Legacy:** `M0.46.r04` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Unavailable source behavior,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.r02.
**When** выполнен ограниченный результат `M0.46.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Unavailable source behavior.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-146 / M0.46.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 340](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.153: Fork cutoff uses newest values.

**ID:** `1-153` · **Legacy:** `M0.46.r05` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Fork cutoff uses newest values,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.r02.
**When** выполнен ограниченный результат `M0.46.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Fork cutoff uses newest values.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-146 / M0.46.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 341](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.154: Job/session restart recovery.

**ID:** `1-154` · **Legacy:** `M0.48.r06` · **Parent:** `M0.48` · **FR:** FR2, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Job/session restart recovery,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.48.r04–M0.48.r05.
**When** выполнен ограниченный результат `M0.48.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Job/session restart recovery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-141 / M0.48.r04, 1-147 / M0.48.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 357](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.155: Reconcile Step/Attempt counters.

**ID:** `1-155` · **Legacy:** `M0.45.r09` · **Parent:** `M0.45` · **FR:** FR3, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile Step/Attempt counters,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.45.r01–M0.45.r08.
**When** выполнен ограниченный результат `M0.45.r09` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile Step/Attempt counters.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-138 / M0.45.r01, 1-142 / M0.45.r02, 1-143 / M0.45.r03, 1-148 / M0.45.r04, 1-149 / M0.45.r05, 1-144 / M0.45.r06, 1-145 / M0.45.r07, 1-150 / M0.45.r08.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 336](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.156: Move retains instruction epoch.

**ID:** `1-156` · **Legacy:** `M0.46.r06` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Move retains instruction epoch,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.r03.
**When** выполнен ограниченный результат `M0.46.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Move retains instruction epoch.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-151 / M0.46.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 342](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.157: Revert/compaction epoch transition.

**ID:** `1-157` · **Legacy:** `M0.46.r07` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Revert/compaction epoch transition,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.r03.
**When** выполнен ограниченный результат `M0.46.r07` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Revert/compaction epoch transition.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-151 / M0.46.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 343](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.158: Reconcile producers and update ordering.

**ID:** `1-158` · **Legacy:** `M0.46.r08` · **Parent:** `M0.46` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile producers and update ordering,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.r01–M0.46.r07.
**When** выполнен ограниченный результат `M0.46.r08` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile producers and update ordering.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-139 / M0.46.r01, 1-146 / M0.46.r02, 1-151 / M0.46.r03, 1-152 / M0.46.r04, 1-153 / M0.46.r05, 1-156 / M0.46.r06, 1-157 / M0.46.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 344](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.159: Strategy selection order (later registration wins).

**ID:** `1-159` · **Legacy:** `M0.47.r01` · **Parent:** `M0.47` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Strategy selection order (later registration wins),
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.
**When** выполнен ограниченный результат `M0.47.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Strategy selection order (later registration wins).
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-139 / M0.46.r01, 1-146 / M0.46.r02, 1-151 / M0.46.r03, 1-152 / M0.46.r04, 1-153 / M0.46.r05, 1-156 / M0.46.r06, 1-157 / M0.46.r07, 1-158 / M0.46.r08.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 345](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.160: Prepared request observable at strategy boundary.

**ID:** `1-160` · **Legacy:** `M0.47.r02` · **Parent:** `M0.47` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Prepared request observable at strategy boundary,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.47.r01.
**When** выполнен ограниченный результат `M0.47.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Prepared request observable at strategy boundary.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-159 / M0.47.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 346](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.161: Replacement window persisted.

**ID:** `1-161` · **Legacy:** `M0.47.r03` · **Parent:** `M0.47` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Replacement window persisted,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.47.r02.
**When** выполнен ограниченный результат `M0.47.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Replacement window persisted.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-160 / M0.47.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 347](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.162: Strategy rejection/interruption.

**ID:** `1-162` · **Legacy:** `M0.47.r05` · **Parent:** `M0.47` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Strategy rejection/interruption,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.47.r02.
**When** выполнен ограниченный результат `M0.47.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Strategy rejection/interruption.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-160 / M0.47.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 349](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.163: Usage/checkpoint after compaction.

**ID:** `1-163` · **Legacy:** `M0.47.r04` · **Parent:** `M0.47` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Usage/checkpoint after compaction,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.47.r03.
**When** выполнен ограниченный результат `M0.47.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Usage/checkpoint after compaction.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-161 / M0.47.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 348](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.164: Overflow recovery branch.

**ID:** `1-164` · **Legacy:** `M0.47.r06` · **Parent:** `M0.47` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Overflow recovery branch,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.47.r04.
**When** выполнен ограниченный результат `M0.47.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Overflow recovery branch.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-163 / M0.47.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 350](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.165: Reconcile policy and native strategy boundary.

**ID:** `1-165` · **Legacy:** `M0.47.r07` · **Parent:** `M0.47` · **FR:** FR4, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile policy and native strategy boundary,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.47.r01–M0.47.r06.
**When** выполнен ограниченный результат `M0.47.r07` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile policy and native strategy boundary.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-159 / M0.47.r01, 1-160 / M0.47.r02, 1-161 / M0.47.r03, 1-163 / M0.47.r04, 1-162 / M0.47.r05, 1-164 / M0.47.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 351](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.166: Compaction control pending/conflict/result.

**ID:** `1-166` · **Legacy:** `M0.48.r02` · **Parent:** `M0.48` · **FR:** FR2, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Compaction control pending/conflict/result,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.47.
**When** выполнен ограниченный результат `M0.48.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Compaction control pending/conflict/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-159 / M0.47.r01, 1-160 / M0.47.r02, 1-161 / M0.47.r03, 1-163 / M0.47.r04, 1-162 / M0.47.r05, 1-164 / M0.47.r06, 1-165 / M0.47.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 353](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.167: Ordering/cancel of pending controls.

**ID:** `1-167` · **Legacy:** `M0.48.r03` · **Parent:** `M0.48` · **FR:** FR2, FR5, FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Ordering/cancel of pending controls,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.48.r01–M0.48.r02.
**When** выполнен ограниченный результат `M0.48.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Ordering/cancel of pending controls.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-140 / M0.48.r01, 1-166 / M0.48.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 354](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.168: Per R1–R7 group map capability→scenario→evidence.

**ID:** `1-168` · **Legacy:** `M0.64.r01` · **Parent:** `M0.64` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Per R1–R7 group map capability→scenario→evidence,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31–63.
**When** выполнен ограниченный результат `M0.64.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Per R1–R7 group map capability→scenario→evidence.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-002 / M0.32.r02.GAP-ADC, 1-005 / M0.32.r02.GAP-EXTERNAL, 1-003 / M0.32.r02.GAP-IAM, 1-004 / M0.32.r02.GAP-LOCAL, 1-001 / M0.32.r02.direct-auth-resolution, 1-006 / M0.32.r03, 1-007 / M0.32.r04, 1-008 / M0.32.r05, 1-009 / M0.32.r06, 1-010 / M0.32.r07, 1-011 / M0.33.r01, 1-019 / M0.33.r02, 1-020 / M0.33.r03, 1-021 / M0.33.r04, 1-022 / M0.33.r05, 1-023 / M0.33.r06, 1-040 / M0.33.r07, 1-012 / M0.34.r01, 1-024 / M0.34.r02, 1-025 / M0.34.r03, 1-026 / M0.34.r04, 1-041 / M0.34.r05, 1-013 / M0.35.r01, 1-027 / M0.35.r02, 1-028 / M0.35.r03, 1-029 / M0.35.r04, 1-030 / M0.35.r05, 1-042 / M0.35.r06, 1-014 / M0.36.r01, 1-031 / M0.36.r02, 1-032 / M0.36.r03, 1-043 / M0.36.r04, 1-066 / M0.37.r01, 1-097 / M0.37.r02, 1-112 / M0.37.r03, 1-119 / M0.37.r04, 1-015 / M0.38.r01, 1-033 / M0.38.r02, 1-034 / M0.38.r03, 1-044 / M0.38.r04, 1-048 / M0.39.r01, 1-067 / M0.39.r02, 1-068 / M0.39.r03, 1-098 / M0.39.r04, 1-113 / M0.39.r05, 1-120 / M0.39.r06, 1-049 / M0.40.r01, 1-069 / M0.40.r02, 1-099 / M0.40.r03, 1-100 / M0.40.r04, 1-114 / M0.40.r05, 1-050 / M0.41.r01, 1-070 / M0.41.r02, 1-071 / M0.41.r03, 1-072 / M0.41.r04, 1-101 / M0.41.r05, 1-051 / M0.42.r01, 1-073 / M0.42.r02, 1-102 / M0.42.r03, 1-115 / M0.42.r04, 1-124 / M0.43.r01, 1-125 / M0.43.r02, 1-126 / M0.43.r03, 1-127 / M0.43.r04, 1-052 / M0.43.r05, 1-130 / M0.43.r06, 1-128 / M0.44.r01, 1-131 / M0.44.r02, 1-132 / M0.44.r03, 1-133 / M0.44.r04, 1-136 / M0.44.r05, 1-134 / M0.44.r06, 1-135 / M0.44.r07, 1-137 / M0.44.r08, 1-138 / M0.45.r01, 1-142 / M0.45.r02, 1-143 / M0.45.r03, 1-148 / M0.45.r04, 1-149 / M0.45.r05, 1-144 / M0.45.r06, 1-145 / M0.45.r07, 1-150 / M0.45.r08, 1-155 / M0.45.r09, 1-139 / M0.46.r01, 1-146 / M0.46.r02, 1-151 / M0.46.r03, 1-152 / M0.46.r04, 1-153 / M0.46.r05, 1-156 / M0.46.r06, 1-157 / M0.46.r07, 1-158 / M0.46.r08, 1-159 / M0.47.r01, 1-160 / M0.47.r02, 1-161 / M0.47.r03, 1-163 / M0.47.r04, 1-162 / M0.47.r05, 1-164 / M0.47.r06, 1-165 / M0.47.r07, 1-140 / M0.48.r01, 1-166 / M0.48.r02, 1-167 / M0.48.r03, 1-141 / M0.48.r04, 1-147 / M0.48.r05, 1-154 / M0.48.r06, 1-016 / M0.49.r01, 1-035 / M0.49.r02, 1-036 / M0.49.r03, 1-045 / M0.49.r04, 1-053 / M0.50.r01, 1-074 / M0.50.r02, 1-075 / M0.50.r03, 1-103 / M0.50.r04, 1-054 / M0.51.r01, 1-076 / M0.51.r02, 1-104 / M0.51.r03, 1-055 / M0.52.r01, 1-077 / M0.52.r02, 1-105 / M0.52.r03, 1-116 / M0.52.r04, 1-017 / M0.53.r01, 1-037 / M0.53.r02, 1-038 / M0.53.r03, 1-039 / M0.53.r04, 1-046 / M0.53.r05, 1-056 / M0.54.r01, 1-078 / M0.54.r02, 1-079 / M0.54.r03, 1-106 / M0.54.r04, 1-057 / M0.55.r01, 1-080 / M0.55.r02, 1-081 / M0.55.r03, 1-058 / M0.55.r04, 1-082 / M0.55.r05, 1-083 / M0.55.r06, 1-059 / M0.56.r01, 1-084 / M0.56.r02, 1-018 / M0.56.r03, 1-107 / M0.56.r04, 1-060 / M0.57.r01, 1-085 / M0.57.r02, 1-086 / M0.57.r03, 1-087 / M0.57.r04, 1-088 / M0.57.r05, 1-089 / M0.57.r06, 1-061 / M0.58.r01, 1-090 / M0.58.r02, 1-108 / M0.58.r03, 1-091 / M0.58.r04, 1-062 / M0.59.r01, 1-092 / M0.59.r02, 1-109 / M0.59.r03, 1-117 / M0.60.r01, 1-121 / M0.60.r02, 1-122 / M0.60.r03, 1-129 / M0.60.r04, 1-063 / M0.61.r01, 1-093 / M0.61.r02, 1-094 / M0.61.r03, 1-110 / M0.61.r04, 1-118 / M0.62.r01, 1-123 / M0.62.r02, 1-064 / M0.63.r01, 1-095 / M0.63.r02, 1-096 / M0.63.r03, 1-111 / M0.63.r04.
**Остальные source gates:** M0.31.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 419](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.169: Resolve each unmapped claim/feature or retain blocker.

**ID:** `1-169` · **Legacy:** `M0.64.r02` · **Parent:** `M0.64` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Resolve each unmapped claim/feature or retain blocker,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.64.r01.
**When** выполнен ограниченный результат `M0.64.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Resolve each unmapped claim/feature or retain blocker.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-168 / M0.64.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 420](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.170: Reconcile counts; relation-only links do not imply capability.

**ID:** `1-170` · **Legacy:** `M0.64.r03` · **Parent:** `M0.64` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Reconcile counts; relation-only links do not imply capability,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.64.r02.
**When** выполнен ограниченный результат `M0.64.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile counts; relation-only links do not imply capability.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-169 / M0.64.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 421](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.171: Verify all M0.01–64 statuses/dependencies.

**ID:** `1-171` · **Legacy:** `M0.65.r01` · **Parent:** `M0.65` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Verify all M0.01–64 statuses/dependencies,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.64.
**When** выполнен ограниченный результат `M0.65.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Verify all M0.01–64 statuses/dependencies.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-168 / M0.64.r01, 1-169 / M0.64.r02, 1-170 / M0.64.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 422](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.172: Проверить воспроизводимость обязательного эталона К/Н и численных gates; переиспользовать принятые наблюдения, новые Original-запуски только для выявленных пробелов.

**ID:** `1-172` · **Legacy:** `M0.65.r02` · **Parent:** `M0.65` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Проверить воспроизводимость обязательного эталона К/Н и численных gates; переиспользовать принятые наблюдения, новые Original-запуски только для выявленных пробелов,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.65.r01.
**When** выполнен ограниченный результат `M0.65.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Проверить воспроизводимость обязательного эталона К/Н и численных gates; переиспользовать принятые наблюдения, новые Original-запуски только для выявленных пробелов.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-171 / M0.65.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 423](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.173: Enumerate remaining mandatory unknowns; must be empty.

**ID:** `1-173` · **Legacy:** `M0.65.r03` · **Parent:** `M0.65` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Enumerate remaining mandatory unknowns; must be empty,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.65.r01.
**When** выполнен ограниченный результат `M0.65.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Enumerate remaining mandatory unknowns; must be empty.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-171 / M0.65.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 424](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Story 1.174: Final M0 closure act with evidence links.

**ID:** `1-174` · **Legacy:** `M0.65.r04` · **Parent:** `M0.65` · **FR:** FR23 · **Статус:** `planned`.

As a разработчик переноса,
I want Final M0 closure act with evidence links,
So that получить проверяемый эталон ровно этого исхода для Rust.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.65.r02–M0.65.r03.
**When** выполнен ограниченный результат `M0.65.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Final M0 closure act with evidence links.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 1-172 / M0.65.r02, 1-173 / M0.65.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 425](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `specs/rust-migration-tasks.md`, `specs/rust-atomic-plan-m0-m4.md`, `rust/e2e/tests/`.

### Шаблоны семейств — не исполняемые истории

| Legacy pattern | Результат после уточнения inventory | Источник |
| --- | --- | --- |
| `M0.29.r-param.<parameter-id>.<variant-id>` | Один оставшийся CLI вариант: контракт и ссылка К/Н связаны с ledger ID; только непокрытый исход/эффект получает запуск. | `specs/rust-atomic-plan-m0-m4.md:622` |
| `M0.29.r-profile.<profile-id>.<case-id>` | Один обязательный исход профиля: достаточное доказательство К/Н; при новом запуске сохранены исход/эффекты и cleanup. | `specs/rust-atomic-plan-m0-m4.md:623` |

## Epic 2: Существующие плагины продолжают работать

Неизменённые sample Promise/Effect/legacy/TUI плагины работают через принятый compatibility bridge; готовая readiness сохраняется.

**Legacy phase:** `M1`. **Историй:** 1. **FR:** FR6, FR7, FR8, FR23. Все NFR обязательны в относящемся scope.

### Story 2.1: Сохранить принятую совместимость моста плагинов

**ID:** `2-001` · **Legacy:** `M1.accepted-readiness` · **Parent:** `M1.10` · **FR:** FR6, FR7, FR8, FR23 · **Статус:** `accepted`.

As a пользователь OpenCode,
I want Сохранить принятую совместимость моста плагинов,
So that неизменённые sample Promise/Effect/legacy/TUI плагины работают через принятый compatibility bridge; готовая readiness сохраняется.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Принятый declaration foundation; исторически M1 принят.
**When** выполнен ограниченный результат `M1.accepted-readiness` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Принятая M1 bridge readiness и акты M1.01–10 доступны; unchanged plugin/scopes/reentry/lifetime/TUI proofs переиспользованы в своём scope. Полная plugin/embedded/Workerd совместимость не объявлена принятой.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-m1-closure.md, строка 1](../../specs/rust-m1-closure.md).
**Поверхности для brief:** `rust/cli/src/main.rs`, `rust/bridge-host/main.ts`.

## Epic 3: Автономный запрос от ввода до сохранённого ответа

Пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Legacy phase:** `M2`. **Историй:** 41. **FR:** FR2, FR3, FR6, FR10, FR17, FR23. Все NFR обязательны в относящемся scope.

### Story 3.1: Перечень всех экспериментальных операций с публичными входами/выходами.

**ID:** `3-001` · **Legacy:** `M2.01.r01` · **Parent:** `M2.01` · **FR:** FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Перечень всех экспериментальных операций с публичными входами/выходами,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.
**When** выполнен ограниченный результат `M2.01.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Перечень всех экспериментальных операций с публичными входами/выходами.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 434](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.2: Durable store create/open и schema version.

**ID:** `3-002` · **Legacy:** `M2.02.r01` · **Parent:** `M2.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Durable store create/open и schema version,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M1.
**When** выполнен ограниченный результат `M2.02.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Durable store create/open и schema version.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 437](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.3: Загружается unchanged JS plugin.

**ID:** `3-003` · **Legacy:** `M2.05.r01` · **Parent:** `M2.05` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Загружается unchanged JS plugin,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M1.
**When** выполнен ограниченный результат `M2.05.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Загружается unchanged JS plugin.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 452](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.4: Связать каждую операцию с M0 scenario и оставить точный delta.

**ID:** `3-004` · **Legacy:** `M2.01.r02` · **Parent:** `M2.01` · **FR:** FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Связать каждую операцию с M0 scenario и оставить точный delta,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.01.r01.
**When** выполнен ограниченный результат `M2.01.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Связать каждую операцию с M0 scenario и оставить точный delta.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-001 / M2.01.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 435](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.5: Atomic write и recovery после прерывания записи.

**ID:** `3-005` · **Legacy:** `M2.02.r02` · **Parent:** `M2.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Atomic write и recovery после прерывания записи,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.02.r01.
**When** выполнен ограниченный результат `M2.02.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Atomic write и recovery после прерывания записи.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-002 / M2.02.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 438](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.6: Malformed/unknown schema даёт public error.

**ID:** `3-006` · **Legacy:** `M2.02.r03` · **Parent:** `M2.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Malformed/unknown schema даёт public error,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.02.r01.
**When** выполнен ограниченный результат `M2.02.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Malformed/unknown schema даёт public error.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-002 / M2.02.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 439](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.7: Plugin transform действует на объявленной фазе одного request.

**ID:** `3-007` · **Legacy:** `M2.05.r02` · **Parent:** `M2.05` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Plugin transform действует на объявленной фазе одного request,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.05.r01.
**When** выполнен ограниченный результат `M2.05.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Plugin transform действует на объявленной фазе одного request.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-003 / M2.05.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 453](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.8: Граница scope: M6 consumers вынесены, список не содержит их как закрытых.

**ID:** `3-008` · **Legacy:** `M2.01.r03` · **Parent:** `M2.01` · **FR:** FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Граница scope: M6 consumers вынесены, список не содержит их как закрытых,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.01.r02.
**When** выполнен ограниченный результат `M2.01.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Граница scope: M6 consumers вынесены, список не содержит их как закрытых.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-004 / M2.01.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 436](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.9: Reopen возвращает те же подтверждённые записи.

**ID:** `3-009` · **Legacy:** `M2.02.r04` · **Parent:** `M2.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reopen возвращает те же подтверждённые записи,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.02.r02.
**When** выполнен ограниченный результат `M2.02.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reopen возвращает те же подтверждённые записи.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-005 / M2.02.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 440](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.10: Проверены выходной request, plugin error и dispose.

**ID:** `3-010` · **Legacy:** `M2.05.r03` · **Parent:** `M2.05` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Проверены выходной request, plugin error и dispose,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.05.r02.
**When** выполнен ограниченный результат `M2.05.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Проверены выходной request, plugin error и dispose.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-007 / M2.05.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 454](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.11: Один writer, доказать отсутствие TS writer.

**ID:** `3-011` · **Legacy:** `M2.02.r05` · **Parent:** `M2.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Один writer, доказать отсутствие TS writer,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.02.r04.
**When** выполнен ограниченный результат `M2.02.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один writer, доказать отсутствие TS writer.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-009 / M2.02.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 441](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.12: Регистрируется deterministic safe tool.

**ID:** `3-012` · **Legacy:** `M2.06.r01` · **Parent:** `M2.06` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Регистрируется deterministic safe tool,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.05.
**When** выполнен ограниченный результат `M2.06.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Регистрируется deterministic safe tool.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-003 / M2.05.r01, 3-007 / M2.05.r02, 3-010 / M2.05.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 455](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.13: Native protocol отправляет text request и возвращает text.

**ID:** `3-013` · **Legacy:** `M2.03.r01` · **Parent:** `M2.03` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Native protocol отправляет text request и возвращает text,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33, M2.02.
**When** выполнен ограниченный результат `M2.03.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Native protocol отправляет text request и возвращает text.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-002 / M2.02.r01, 3-005 / M2.02.r02, 3-006 / M2.02.r03, 3-009 / M2.02.r04, 3-011 / M2.02.r05.
**Остальные source gates:** M0.33.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 442](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.14: Tool исполняется, результат привязан к вызову и сохраняется.

**ID:** `3-014` · **Legacy:** `M2.06.r02` · **Parent:** `M2.06` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Tool исполняется, результат привязан к вызову и сохраняется,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.06.r01.
**When** выполнен ограниченный результат `M2.06.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Tool исполняется, результат привязан к вызову и сохраняется.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-012 / M2.06.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 456](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.15: Публично запрещены shell и произвольная запись в этом tool profile.

**ID:** `3-015` · **Legacy:** `M2.06.r04` · **Parent:** `M2.06` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Публично запрещены shell и произвольная запись в этом tool profile,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.06.r01.
**When** выполнен ограниченный результат `M2.06.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Публично запрещены shell и произвольная запись в этом tool profile.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-012 / M2.06.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 458](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.16: Tool call/result frames сопоставлены по ID.

**ID:** `3-016` · **Legacy:** `M2.03.r02` · **Parent:** `M2.03` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Tool call/result frames сопоставлены по ID,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.03.r01.
**When** выполнен ограниченный результат `M2.03.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Tool call/result frames сопоставлены по ID.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-013 / M2.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 443](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.17: Usage fields сохранены.

**ID:** `3-017` · **Legacy:** `M2.03.r03` · **Parent:** `M2.03` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Usage fields сохранены,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.03.r01.
**When** выполнен ограниченный результат `M2.03.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Usage fields сохранены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-013 / M2.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 444](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.18: Provider error переводится в заявленный terminal result.

**ID:** `3-018` · **Legacy:** `M2.03.r04` · **Parent:** `M2.03` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Provider error переводится в заявленный terminal result,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.03.r01.
**When** выполнен ограниченный результат `M2.03.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Provider error переводится в заявленный terminal result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-013 / M2.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 445](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.19: Stream cancel закрывает все принадлежащие ресурсы.

**ID:** `3-019` · **Legacy:** `M2.03.r05` · **Parent:** `M2.03` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Stream cancel закрывает все принадлежащие ресурсы,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.03.r01.
**When** выполнен ограниченный результат `M2.03.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stream cancel закрывает все принадлежащие ресурсы.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-013 / M2.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 446](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.20: Публичное создание Session возвращает устойчивый ID.

**ID:** `3-020` · **Legacy:** `M2.04.r01` · **Parent:** `M2.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Публичное создание Session возвращает устойчивый ID,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.02–03.
**When** выполнен ограниченный результат `M2.04.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Публичное создание Session возвращает устойчивый ID.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-002 / M2.02.r01, 3-005 / M2.02.r02, 3-006 / M2.02.r03, 3-009 / M2.02.r04, 3-011 / M2.02.r05, 3-013 / M2.03.r01, 3-016 / M2.03.r02, 3-017 / M2.03.r03, 3-018 / M2.03.r04, 3-019 / M2.03.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 447](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.21: Модель продолжает после tool и завершает ответ.

**ID:** `3-021` · **Legacy:** `M2.06.r03` · **Parent:** `M2.06` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Модель продолжает после tool и завершает ответ,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.06.r02,M2.03.
**When** выполнен ограниченный результат `M2.06.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Модель продолжает после tool и завершает ответ.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-013 / M2.03.r01, 3-016 / M2.03.r02, 3-017 / M2.03.r03, 3-018 / M2.03.r04, 3-019 / M2.03.r05, 3-014 / M2.06.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 457](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.22: Interrupt активного provider stream завершает его и состояние.

**ID:** `3-022` · **Legacy:** `M2.07.r01` · **Parent:** `M2.07` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Interrupt активного provider stream завершает его и состояние,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.03.
**When** выполнен ограниченный результат `M2.07.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Interrupt активного provider stream завершает его и состояние.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-013 / M2.03.r01, 3-016 / M2.03.r02, 3-017 / M2.03.r03, 3-018 / M2.03.r04, 3-019 / M2.03.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 459](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.23: Prompt привязан к этому ID и истории.

**ID:** `3-023` · **Legacy:** `M2.04.r02` · **Parent:** `M2.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Prompt привязан к этому ID и истории,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.04.r01.
**When** выполнен ограниченный результат `M2.04.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Prompt привязан к этому ID и истории.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-020 / M2.04.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 448](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.24: Interrupt активного safe tool завершает принадлежащую работу.

**ID:** `3-024` · **Legacy:** `M2.07.r02` · **Parent:** `M2.07` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Interrupt активного safe tool завершает принадлежащую работу,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.06.
**When** выполнен ограниченный результат `M2.07.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Interrupt активного safe tool завершает принадлежащую работу.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-012 / M2.06.r01, 3-014 / M2.06.r02, 3-021 / M2.06.r03, 3-015 / M2.06.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 460](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.25: Stream text/event и завершающее состояние.

**ID:** `3-025` · **Legacy:** `M2.04.r03` · **Parent:** `M2.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Stream text/event и завершающее состояние,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.04.r02.
**When** выполнен ограниченный результат `M2.04.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stream text/event и завершающее состояние.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-023 / M2.04.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 449](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.26: После обоих исходов нет активного owned task.

**ID:** `3-026` · **Legacy:** `M2.07.r03` · **Parent:** `M2.07` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want После обоих исходов нет активного owned task,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.07.r01–M2.07.r02.
**When** выполнен ограниченный результат `M2.07.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** После обоих исходов нет активного owned task.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-022 / M2.07.r01, 3-024 / M2.07.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 461](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.27: Ошибка оставляет документированное terminal состояние.

**ID:** `3-027` · **Legacy:** `M2.04.r04` · **Parent:** `M2.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Ошибка оставляет документированное terminal состояние,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.04.r03.
**When** выполнен ограниченный результат `M2.04.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Ошибка оставляет документированное terminal состояние.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-025 / M2.04.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 450](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.28: После reopen истории видны prompt/ответ.

**ID:** `3-028` · **Legacy:** `M2.04.r05` · **Parent:** `M2.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want После reopen истории видны prompt/ответ,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.04.r04.
**When** выполнен ограниченный результат `M2.04.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** После reopen истории видны prompt/ответ.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-027 / M2.04.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 451](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.29: Остановить процесс после подтверждённой истории.

**ID:** `3-029` · **Legacy:** `M2.08.r01` · **Parent:** `M2.08` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Остановить процесс после подтверждённой истории,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.04.
**When** выполнен ограниченный результат `M2.08.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Остановить процесс после подтверждённой истории.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-020 / M2.04.r01, 3-023 / M2.04.r02, 3-025 / M2.04.r03, 3-027 / M2.04.r04, 3-028 / M2.04.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 462](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.30: CLI принимает prompt и возвращает success/error.

**ID:** `3-030` · **Legacy:** `M2.09.r01` · **Parent:** `M2.09` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want CLI принимает prompt и возвращает success/error,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.04.
**When** выполнен ограниченный результат `M2.09.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** CLI принимает prompt и возвращает success/error.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-020 / M2.04.r01, 3-023 / M2.04.r02, 3-025 / M2.04.r03, 3-027 / M2.04.r04, 3-028 / M2.04.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 465](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.31: Reopen читает прежнюю history/tool results.

**ID:** `3-031` · **Legacy:** `M2.08.r02` · **Parent:** `M2.08` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reopen читает прежнюю history/tool results,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.08.r01.
**When** выполнен ограниченный результат `M2.08.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reopen читает прежнюю history/tool results.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-029 / M2.08.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 463](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.32: HTTP auth/success/error для той же операции.

**ID:** `3-032` · **Legacy:** `M2.09.r02` · **Parent:** `M2.09` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want HTTP auth/success/error для той же операции,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.09.r01.
**When** выполнен ограниченный результат `M2.09.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** HTTP auth/success/error для той же операции.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-030 / M2.09.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 466](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.33: Доказано отсутствие неявного TS SessionRunner запуска.

**ID:** `3-033` · **Legacy:** `M2.08.r03` · **Parent:** `M2.08` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Доказано отсутствие неявного TS SessionRunner запуска,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.08.r02.
**When** выполнен ограниченный результат `M2.08.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Доказано отсутствие неявного TS SessionRunner запуска.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-031 / M2.08.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 464](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.34: SSE framing/disconnect/cancel.

**ID:** `3-034` · **Legacy:** `M2.09.r03` · **Parent:** `M2.09` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want SSE framing/disconnect/cancel,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.09.r02.
**When** выполнен ограниченный результат `M2.09.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** SSE framing/disconnect/cancel.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-032 / M2.09.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 467](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.35: Сравнить результат CLI и HTTP на одном prompt.

**ID:** `3-035` · **Legacy:** `M2.09.r04` · **Parent:** `M2.09` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Сравнить результат CLI и HTTP на одном prompt,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.09.r01–M2.09.r03.
**When** выполнен ограниченный результат `M2.09.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сравнить результат CLI и HTTP на одном prompt.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-030 / M2.09.r01, 3-032 / M2.09.r02, 3-034 / M2.09.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 468](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.36: Полный замороженный deterministic M2 corpus.

**ID:** `3-036` · **Legacy:** `M2.10.r01` · **Parent:** `M2.10` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Полный замороженный deterministic M2 corpus,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.01–09.
**When** выполнен ограниченный результат `M2.10.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Полный замороженный deterministic M2 corpus.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-001 / M2.01.r01, 3-004 / M2.01.r02, 3-008 / M2.01.r03, 3-002 / M2.02.r01, 3-005 / M2.02.r02, 3-006 / M2.02.r03, 3-009 / M2.02.r04, 3-011 / M2.02.r05, 3-013 / M2.03.r01, 3-016 / M2.03.r02, 3-017 / M2.03.r03, 3-018 / M2.03.r04, 3-019 / M2.03.r05, 3-020 / M2.04.r01, 3-023 / M2.04.r02, 3-025 / M2.04.r03, 3-027 / M2.04.r04, 3-028 / M2.04.r05, 3-003 / M2.05.r01, 3-007 / M2.05.r02, 3-010 / M2.05.r03, 3-012 / M2.06.r01, 3-014 / M2.06.r02, 3-021 / M2.06.r03, 3-015 / M2.06.r04, 3-022 / M2.07.r01, 3-024 / M2.07.r02, 3-026 / M2.07.r03, 3-029 / M2.08.r01, 3-031 / M2.08.r02, 3-033 / M2.08.r03, 3-030 / M2.09.r01, 3-032 / M2.09.r02, 3-034 / M2.09.r03, 3-035 / M2.09.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 469](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.37: До live-запусков выбрать минимально дорогую пригодную OpenRouter модель; записать источник/дату, ключ не логировать.

**ID:** `3-037` · **Legacy:** `M2.10.r05` · **Parent:** `M2.10` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want До live-запусков выбрать минимально дорогую пригодную OpenRouter модель; записать источник/дату, ключ не логировать,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.10.r01.
**When** выполнен ограниченный результат `M2.10.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** До live-запусков выбрать минимально дорогую пригодную OpenRouter модель; записать источник/дату, ключ не логировать.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-036 / M2.10.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 473](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.38: Отдельный live stream smoke.

**ID:** `3-038` · **Legacy:** `M2.10.r02` · **Parent:** `M2.10` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Отдельный live stream smoke,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.10.r05.
**When** выполнен ограниченный результат `M2.10.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отдельный live stream smoke.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-037 / M2.10.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 470](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.39: Live tool continuation.

**ID:** `3-039` · **Legacy:** `M2.10.r03` · **Parent:** `M2.10` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Live tool continuation,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.10.r02.
**When** выполнен ограниченный результат `M2.10.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Live tool continuation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-038 / M2.10.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 471](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.40: Live cancellation and cleanup.

**ID:** `3-040` · **Legacy:** `M2.10.r04` · **Parent:** `M2.10` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Live cancellation and cleanup,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.10.r02.
**When** выполнен ограниченный результат `M2.10.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Live cancellation and cleanup.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-038 / M2.10.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 472](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

### Story 3.41: Closure: все M2.01–10, один кандидат, gate prompt→tool→answer→reopen, regression/review/акт.

**ID:** `3-041` · **Legacy:** `M2.11.r01` · **Parent:** `M2.11` · **FR:** FR2, FR3, FR6, FR10, FR17, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Closure: все M2.01–10, один кандидат, gate prompt→tool→answer→reopen, regression/review/акт,
So that пользователь отправляет prompt, получает поток и ответ после безопасного tool, прерывает и открывает историю после рестарта.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.01–10.
**When** выполнен ограниченный результат `M2.11.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Closure: все M2.01–10, один кандидат, gate prompt→tool→answer→reopen, regression/review/акт.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 3-001 / M2.01.r01, 3-004 / M2.01.r02, 3-008 / M2.01.r03, 3-002 / M2.02.r01, 3-005 / M2.02.r02, 3-006 / M2.02.r03, 3-009 / M2.02.r04, 3-011 / M2.02.r05, 3-013 / M2.03.r01, 3-016 / M2.03.r02, 3-017 / M2.03.r03, 3-018 / M2.03.r04, 3-019 / M2.03.r05, 3-020 / M2.04.r01, 3-023 / M2.04.r02, 3-025 / M2.04.r03, 3-027 / M2.04.r04, 3-028 / M2.04.r05, 3-003 / M2.05.r01, 3-007 / M2.05.r02, 3-010 / M2.05.r03, 3-012 / M2.06.r01, 3-014 / M2.06.r02, 3-021 / M2.06.r03, 3-015 / M2.06.r04, 3-022 / M2.07.r01, 3-024 / M2.07.r02, 3-026 / M2.07.r03, 3-029 / M2.08.r01, 3-031 / M2.08.r02, 3-033 / M2.08.r03, 3-030 / M2.09.r01, 3-032 / M2.09.r02, 3-034 / M2.09.r03, 3-035 / M2.09.r04, 3-036 / M2.10.r01, 3-038 / M2.10.r02, 3-039 / M2.10.r03, 3-040 / M2.10.r04, 3-037 / M2.10.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 474](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/target/continuation-worktree/rust/cli/src/agent/execution.rs`, `rust/target/continuation-worktree/rust/cli/src/serve.rs`.

## Epic 4: Сессия продолжает работу после очередей и сбоев

Пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Legacy phase:** `M3`. **Историй:** 72. **FR:** FR2, FR3, FR4, FR5, FR6, FR23. Все NFR обязательны в относящемся scope.

### Story 4.1: Durable enqueue опубликован до wake.

**ID:** `4-001` · **Legacy:** `M3.01.r01` · **Parent:** `M3.01` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Durable enqueue опубликован до wake,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.
**When** выполнен ограниченный результат `M3.01.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Durable enqueue опубликован до wake.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 480](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.2: Same Session resume joins active drain.

**ID:** `4-002` · **Legacy:** `M3.05.r01` · **Parent:** `M3.05` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Same Session resume joins active drain,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.
**When** выполнен ограниченный результат `M3.05.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Same Session resume joins active drain.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 493](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.3: Один LLM stream на Physical Attempt и logical Step record.

**ID:** `4-003` · **Legacy:** `M3.06.r01` · **Parent:** `M3.06` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Один LLM stream на Physical Attempt и logical Step record,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M2.
**When** выполнен ограниченный результат `M3.06.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один LLM stream на Physical Attempt и logical Step record.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 497](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.4: Compose built-in/discovery/guidance/entries into request.

**ID:** `4-004` · **Legacy:** `M3.12.r01` · **Parent:** `M3.12` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Compose built-in/discovery/guidance/entries into request,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.46.
**When** выполнен ограниченный результат `M3.12.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Compose built-in/discovery/guidance/entries into request.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.46.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 517](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.5: Inbox consume и visible message атомарны.

**ID:** `4-005` · **Legacy:** `M3.01.r02` · **Parent:** `M3.01` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Inbox consume и visible message атомарны,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01.r01.
**When** выполнен ограниченный результат `M3.01.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Inbox consume и visible message атомарны.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 481](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.6: resume:false только admit.

**ID:** `4-006` · **Legacy:** `M3.01.r03` · **Parent:** `M3.01` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want resume:false только admit,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01.r01.
**When** выполнен ограниченный результат `M3.01.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** resume:false только admit.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 482](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.7: Prompt wakeups coalesce.

**ID:** `4-007` · **Legacy:** `M3.05.r02` · **Parent:** `M3.05` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Prompt wakeups coalesce,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.05.r01.
**When** выполнен ограниченный результат `M3.05.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Prompt wakeups coalesce.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-002 / M3.05.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 494](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.8: Different Sessions run concurrently.

**ID:** `4-008` · **Legacy:** `M3.05.r03` · **Parent:** `M3.05` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Different Sessions run concurrently,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.05.r01.
**When** выполнен ограниченный результат `M3.05.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Different Sessions run concurrently.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-002 / M3.05.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 495](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.9: Coordinator keyed by Session ID; Location resolved at drain.

**ID:** `4-009` · **Legacy:** `M3.05.r04` · **Parent:** `M3.05` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Coordinator keyed by Session ID; Location resolved at drain,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.05.r01.
**When** выполнен ограниченный результат `M3.05.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Coordinator keyed by Session ID; Location resolved at drain.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-002 / M3.05.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 496](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.10: Generic pre-output retry не расходует следующий Step.

**ID:** `4-010` · **Legacy:** `M3.06.r02` · **Parent:** `M3.06` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Generic pre-output retry не расходует следующий Step,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.06.r01.
**When** выполнен ограниченный результат `M3.06.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Generic pre-output retry не расходует следующий Step.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-003 / M3.06.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 498](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.11: Новое user input сбрасывает allowance.

**ID:** `4-011` · **Legacy:** `M3.06.r03` · **Parent:** `M3.06` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Новое user input сбрасывает allowance,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.06.r01.
**When** выполнен ограниченный результат `M3.06.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Новое user input сбрасывает allowance.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-003 / M3.06.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 499](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.12: Persist blobs/state/hashes; epoch baseline and chronological updates.

**ID:** `4-012` · **Legacy:** `M3.12.r02` · **Parent:** `M3.12` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Persist blobs/state/hashes; epoch baseline and chronological updates,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12.r01.
**When** выполнен ограниченный результат `M3.12.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Persist blobs/state/hashes; epoch baseline and chronological updates.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 518](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.13: One public producer leaf per M0 NI07 inventory, preserving observed domain.

**ID:** `4-013` · **Legacy:** `M3.12.r03` · **Parent:** `M3.12` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want One public producer leaf per M0 NI07 inventory, preserving observed domain,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12.r01.
**When** выполнен ограниченный результат `M3.12.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One public producer leaf per M0 NI07 inventory, preserving observed domain.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 519](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.14: Pending user duplicate: first wins.

**ID:** `4-014` · **Legacy:** `M3.02.r01` · **Parent:** `M3.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Pending user duplicate: first wins,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01.
**When** выполнен ограниченный результат `M3.02.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Pending user duplicate: first wins.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01, 4-005 / M3.01.r02, 4-006 / M3.01.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 483](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.15: Cancel queued item до delivery.

**ID:** `4-015` · **Legacy:** `M3.03.r01` · **Parent:** `M3.03` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cancel queued item до delivery,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01.
**When** выполнен ограниченный результат `M3.03.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancel queued item до delivery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01, 4-005 / M3.01.r02, 4-006 / M3.01.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 486](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.16: Batch of steers сбрасывает allowance единожды.

**ID:** `4-016` · **Legacy:** `M3.06.r04` · **Parent:** `M3.06` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Batch of steers сбрасывает allowance единожды,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.06.r03.
**When** выполнен ограниченный результат `M3.06.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Batch of steers сбрасывает allowance единожды.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-011 / M3.06.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 500](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.17: Interrupt active local ownership chain.

**ID:** `4-017` · **Legacy:** `M3.10.r01` · **Parent:** `M3.10` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Interrupt active local ownership chain,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.05.
**When** выполнен ограниченный результат `M3.10.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Interrupt active local ownership chain.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-002 / M3.05.r01, 4-007 / M3.05.r02, 4-008 / M3.05.r03, 4-009 / M3.05.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 511](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.18: Runner/model/tool/permissions scoped to Location.

**ID:** `4-018` · **Legacy:** `M3.11.r01` · **Parent:** `M3.11` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Runner/model/tool/permissions scoped to Location,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.05.
**When** выполнен ограниченный результат `M3.11.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Runner/model/tool/permissions scoped to Location.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-002 / M3.05.r01, 4-007 / M3.05.r02, 4-008 / M3.05.r03, 4-009 / M3.05.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 514](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.19: Reconcile producer inventory and render order.

**ID:** `4-019` · **Legacy:** `M3.12.r04` · **Parent:** `M3.12` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reconcile producer inventory and render order,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12.r01–M3.12.r03.
**When** выполнен ограниченный результат `M3.12.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconcile producer inventory and render order.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 520](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.20: Background job durable start/progress/result.

**ID:** `4-020` · **Legacy:** `M3.18.r01` · **Parent:** `M3.18` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Background job durable start/progress/result,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01.
**When** выполнен ограниченный результат `M3.18.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Background job durable start/progress/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01, 4-005 / M3.01.r02, 4-006 / M3.01.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 538](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.21: Durable event contains irreducible fact only.

**ID:** `4-021` · **Legacy:** `M3.19.r01` · **Parent:** `M3.19` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Durable event contains irreducible fact only,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01.
**When** выполнен ограниченный результат `M3.19.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Durable event contains irreducible fact only.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01, 4-005 / M3.01.r02, 4-006 / M3.01.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 541](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.22: Crash immediately before/after admission.

**ID:** `4-022` · **Legacy:** `M3.20.r01` · **Parent:** `M3.20` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Crash immediately before/after admission,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01.
**When** выполнен ограниченный результат `M3.20.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Crash immediately before/after admission.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01, 4-005 / M3.01.r02, 4-006 / M3.01.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 545](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.23: Delivered duplicate из projection также first wins.

**ID:** `4-023` · **Legacy:** `M3.02.r02` · **Parent:** `M3.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Delivered duplicate из projection также first wins,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.02.r01.
**When** выполнен ограниченный результат `M3.02.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Delivered duplicate из projection также first wins.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-014 / M3.02.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 484](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.24: Synthetic duplicate и cross-session/type conflicts.

**ID:** `4-024` · **Legacy:** `M3.02.r03` · **Parent:** `M3.02` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Synthetic duplicate и cross-session/type conflicts,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.02.r01.
**When** выполнен ограниченный результат `M3.02.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Synthetic duplicate и cross-session/type conflicts.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-014 / M3.02.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 485](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.25: Update queued item до delivery.

**ID:** `4-025` · **Legacy:** `M3.03.r02` · **Parent:** `M3.03` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Update queued item до delivery,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.03.r01.
**When** выполнен ограниченный результат `M3.03.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Update queued item до delivery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-015 / M3.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 487](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.26: Promote queue↔steer до delivery.

**ID:** `4-026` · **Legacy:** `M3.03.r03` · **Parent:** `M3.03` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Promote queue↔steer до delivery,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.03.r01.
**When** выполнен ограниченный результат `M3.03.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Promote queue↔steer до delivery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-015 / M3.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 488](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.27: Reload projected history before continuation.

**ID:** `4-027` · **Legacy:** `M3.07.r01` · **Parent:** `M3.07` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reload projected history before continuation,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.06.
**When** выполнен ограниченный результат `M3.07.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reload projected history before continuation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-003 / M3.06.r01, 4-010 / M3.06.r02, 4-011 / M3.06.r03, 4-016 / M3.06.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 501](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.28: Completion/failure/user interrupt release claim.

**ID:** `4-028` · **Legacy:** `M3.08.r01` · **Parent:** `M3.08` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Completion/failure/user interrupt release claim,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.06.
**When** выполнен ограниченный результат `M3.08.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Completion/failure/user interrupt release claim.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-003 / M3.06.r01, 4-010 / M3.06.r02, 4-011 / M3.06.r03, 4-016 / M3.06.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 505](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.29: Known idle/unowned session is no-op.

**ID:** `4-029` · **Legacy:** `M3.10.r02` · **Parent:** `M3.10` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Known idle/unowned session is no-op,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.10.r01.
**When** выполнен ограниченный результат `M3.10.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Known idle/unowned session is no-op.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-017 / M3.10.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 512](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.30: Unknown Session public error.

**ID:** `4-030` · **Legacy:** `M3.10.r03` · **Parent:** `M3.10` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Unknown Session public error,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.10.r01.
**When** выполнен ограниченный результат `M3.10.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Unknown Session public error.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-017 / M3.10.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 513](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.31: Select plugin instance with isolated cache key.

**ID:** `4-031` · **Legacy:** `M3.11.r02` · **Parent:** `M3.11` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Select plugin instance with isolated cache key,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.11.r01.
**When** выполнен ограниченный результат `M3.11.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Select plugin instance with isolated cache key.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-018 / M3.11.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 515](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.32: Unavailable source retains last known value.

**ID:** `4-032` · **Legacy:** `M3.13.r01` · **Parent:** `M3.13` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Unavailable source retains last known value,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12.
**When** выполнен ограниченный результат `M3.13.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Unavailable source retains last known value.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03, 4-019 / M3.12.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 521](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.33: Session move retains epoch and destination updates are chronological.

**ID:** `4-033` · **Legacy:** `M3.14.r02` · **Parent:** `M3.14` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Session move retains epoch and destination updates are chronological,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12.
**When** выполнен ограниченный результат `M3.14.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Session move retains epoch and destination updates are chronological.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03, 4-019 / M3.12.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 525](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.34: Committed revert clears the instruction epoch when the cutoff removes its last observation.

**ID:** `4-034` · **Legacy:** `M3.14.r03` · **Parent:** `M3.14` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Committed revert clears the instruction epoch when the cutoff removes its last observation,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12, Session revert-контракт M0.46 (интеграция файлов позже в M4.14).
**When** выполнен ограниченный результат `M3.14.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Committed revert clears the instruction epoch when the cutoff removes its last observation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03, 4-019 / M3.12.r04.
**Остальные source gates:** M0.46, M4.14.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 526](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.35: Fork adopts newest values when history cutoff is earlier.

**ID:** `4-035` · **Legacy:** `M3.14.r04` · **Parent:** `M3.14` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Fork adopts newest values when history cutoff is earlier,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12.
**When** выполнен ограниченный результат `M3.14.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Fork adopts newest values when history cutoff is earlier.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03, 4-019 / M3.12.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 527](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.36: Выбор нативного сжатия по возможностям маршрута модели.

**ID:** `4-036` · **Legacy:** `M3.15.r01` · **Parent:** `M3.15` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Выбор нативного сжатия по возможностям маршрута модели,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12.
**When** выполнен ограниченный результат `M3.15.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** OpenAI Responses выбирает trigger и реально вызывает /responses; xAI Responses выбирает endpoint /responses/compact; Chat без поддержки возвращает provider.unsupported-operation без ввода-вывода. Ошибка поддерживаемого trigger не переключает маршрут на endpoint.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03, 4-019 / M3.12.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 528](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.37: Job cancellation releases owned resources.

**ID:** `4-037` · **Legacy:** `M3.18.r02` · **Parent:** `M3.18` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Job cancellation releases owned resources,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.18.r01.
**When** выполнен ограниченный результат `M3.18.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Job cancellation releases owned resources.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-020 / M3.18.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 539](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.38: Projection reconstructs derived state.

**ID:** `4-038` · **Legacy:** `M3.19.r02` · **Parent:** `M3.19` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Projection reconstructs derived state,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.19.r01.
**When** выполнен ограниченный результат `M3.19.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Projection reconstructs derived state.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-021 / M3.19.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 542](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.39: Crash before/after delivery.

**ID:** `4-039` · **Legacy:** `M3.20.r02` · **Parent:** `M3.20` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Crash before/after delivery,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.20.r01.
**When** выполнен ограниченный результат `M3.20.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Crash before/after delivery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-022 / M3.20.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 546](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.40: Safe boundary steering order.

**ID:** `4-040` · **Legacy:** `M3.04.r01` · **Parent:** `M3.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Safe boundary steering order,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.03.
**When** выполнен ограниченный результат `M3.04.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Safe boundary steering order.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-015 / M3.03.r01, 4-025 / M3.03.r02, 4-026 / M3.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 489](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.41: Incomplete stream continuation counters.

**ID:** `4-041` · **Legacy:** `M3.07.r02` · **Parent:** `M3.07` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Incomplete stream continuation counters,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.07.r01.
**When** выполнен ограниченный результат `M3.07.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Incomplete stream continuation counters.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-027 / M3.07.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 502](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.42: Full-context retry ровно один раз после rejection.

**ID:** `4-042` · **Legacy:** `M3.07.r03` · **Parent:** `M3.07` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Full-context retry ровно один раз после rejection,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.07.r01.
**When** выполнен ограниченный результат `M3.07.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Full-context retry ровно один раз после rejection.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-027 / M3.07.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 503](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.43: Shutdown/death preserves claim.

**ID:** `4-043` · **Legacy:** `M3.08.r02` · **Parent:** `M3.08` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Shutdown/death preserves claim,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.08.r01.
**When** выполнен ограниченный результат `M3.08.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Shutdown/death preserves claim.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-028 / M3.08.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 506](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.44: Dispose/cleanup selected instance.

**ID:** `4-044` · **Legacy:** `M3.11.r03` · **Parent:** `M3.11` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Dispose/cleanup selected instance,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.11.r02.
**When** выполнен ограниченный результат `M3.11.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Dispose/cleanup selected instance.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-031 / M3.11.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 516](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.45: Only incomplete initial delta is blocked.

**ID:** `4-045` · **Legacy:** `M3.13.r02` · **Parent:** `M3.13` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Only incomplete initial delta is blocked,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.13.r01.
**When** выполнен ограниченный результат `M3.13.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Only incomplete initial delta is blocked.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-032 / M3.13.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 522](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.46: Recovery source produces chronological update.

**ID:** `4-046` · **Legacy:** `M3.13.r03` · **Parent:** `M3.13` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Recovery source produces chronological update,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.13.r01.
**When** выполнен ограниченный результат `M3.13.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Recovery source produces chronological update.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-032 / M3.13.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 523](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.47: Подготовленный запрос передаётся выбранному механизму маршрута.

**ID:** `4-047` · **Legacy:** `M3.15.r02` · **Parent:** `M3.15` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Подготовленный запрос передаётся выбранному механизму маршрута,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.15.r01.
**When** выполнен ограниченный результат `M3.15.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** В trigger или endpoint попадает подготовленный запрос модели с эффектами применимых request hooks; сверить содержимое на публичной границе.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-036 / M3.15.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 529](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.48: Restart recovers job and Session relation.

**ID:** `4-048` · **Legacy:** `M3.18.r03` · **Parent:** `M3.18` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Restart recovers job and Session relation,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.18.r01–M3.18.r02.
**When** выполнен ограниченный результат `M3.18.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Restart recovers job and Session relation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-020 / M3.18.r01, 4-037 / M3.18.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 540](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.49: Replay cursor/order/reconnect.

**ID:** `4-049` · **Legacy:** `M3.19.r03` · **Parent:** `M3.19` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Replay cursor/order/reconnect,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.19.r02.
**When** выполнен ограниченный результат `M3.19.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Replay cursor/order/reconnect.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-038 / M3.19.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 543](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.50: Idle steers priority.

**ID:** `4-050` · **Legacy:** `M3.04.r02` · **Parent:** `M3.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Idle steers priority,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.04.r01.
**When** выполнен ограниченный результат `M3.04.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Idle steers priority.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-040 / M3.04.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 490](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.51: Compaction priority до move.

**ID:** `4-051` · **Legacy:** `M3.04.r03` · **Parent:** `M3.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Compaction priority до move,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.04.r01.
**When** выполнен ограниченный результат `M3.04.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Проверять приоритет фактической доставки compaction control перед move через рабочую службу сжатия.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-040 / M3.04.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 491](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.52: FIFO выдаёт ровно один queued item перед reevaluation.

**ID:** `4-052` · **Legacy:** `M3.04.r04` · **Parent:** `M3.04` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want FIFO выдаёт ровно один queued item перед reevaluation,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.04.r01.
**When** выполнен ограниченный результат `M3.04.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** FIFO выдаёт ровно один queued item перед reevaluation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-040 / M3.04.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 492](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.53: Durable checkpoint сохраняет attempts/usage.

**ID:** `4-053` · **Legacy:** `M3.07.r04` · **Parent:** `M3.07` · **FR:** FR3 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Durable checkpoint сохраняет attempts/usage,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.07.r01–M3.07.r03.
**When** выполнен ограниченный результат `M3.07.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Durable checkpoint сохраняет attempts/usage.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-027 / M3.07.r01, 4-041 / M3.07.r02, 4-042 / M3.07.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 504](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.54: Live owner takeover rejected.

**ID:** `4-054` · **Legacy:** `M3.08.r03` · **Parent:** `M3.08` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Live owner takeover rejected,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.08.r02.
**When** выполнен ограниченный результат `M3.08.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Live owner takeover rejected.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-043 / M3.08.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 507](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.55: Сохранение и повторная загрузка окна нативного сжатия.

**ID:** `4-055` · **Legacy:** `M3.15.r03` · **Parent:** `M3.15` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Сохранение и повторная загрузка окна нативного сжатия,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.15.r02.
**When** выполнен ограниченный результат `M3.15.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сохранить и повторно загрузить фактическое окно из trigger checkpoint или endpoint replacement вместе с происхождением модели.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-047 / M3.15.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 530](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.56: Replay ownership separate from execution ownership.

**ID:** `4-056` · **Legacy:** `M3.19.r04` · **Parent:** `M3.19` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Replay ownership separate from execution ownership,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.19.r03.
**When** выполнен ограниченный результат `M3.19.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Replay ownership separate from execution ownership.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-049 / M3.19.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 544](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.57: Crash during safe tool and job.

**ID:** `4-057` · **Legacy:** `M3.20.r05` · **Parent:** `M3.20` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Crash during safe tool and job,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.18.
**When** выполнен ограниченный результат `M3.20.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Crash during safe tool and job.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-020 / M3.18.r01, 4-037 / M3.18.r02, 4-048 / M3.18.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 549](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.58: Startup обнаруживает claimed top-level Sessions.

**ID:** `4-058` · **Legacy:** `M3.09.r01` · **Parent:** `M3.09` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Startup обнаруживает claimed top-level Sessions,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.08.
**When** выполнен ограниченный результат `M3.09.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Startup обнаруживает claimed top-level Sessions.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-028 / M3.08.r01, 4-043 / M3.08.r02, 4-054 / M3.08.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 508](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.59: Политика сжатия, usage и публикация checkpoint принадлежат Core.

**ID:** `4-059` · **Legacy:** `M3.15.r04` · **Parent:** `M3.15` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Политика сжатия, usage и публикация checkpoint принадлежат Core,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.15.r03.
**When** выполнен ограниченный результат `M3.15.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Проверить владение Core вокруг route.compact, включая поддерживаемое переопределение результата хуком session.compaction.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-055 / M3.15.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 531](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.60: Move control conflict/cancel/result.

**ID:** `4-060` · **Legacy:** `M3.17.r01` · **Parent:** `M3.17` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Move control conflict/cancel/result,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01–04.
**When** выполнен ограниченный результат `M3.17.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Move control conflict/cancel/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01, 4-005 / M3.01.r02, 4-006 / M3.01.r03, 4-014 / M3.02.r01, 4-023 / M3.02.r02, 4-024 / M3.02.r03, 4-015 / M3.03.r01, 4-025 / M3.03.r02, 4-026 / M3.03.r03, 4-040 / M3.04.r01, 4-050 / M3.04.r02, 4-051 / M3.04.r03, 4-052 / M3.04.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 535](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.61: Crash around claim acquisition/release.

**ID:** `4-061` · **Legacy:** `M3.20.r03` · **Parent:** `M3.20` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Crash around claim acquisition/release,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.08.
**When** выполнен ограниченный результат `M3.20.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Crash around claim acquisition/release.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-028 / M3.08.r01, 4-043 / M3.08.r02, 4-054 / M3.08.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 547](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.62: Crash during provider/stream continuation.

**ID:** `4-062` · **Legacy:** `M3.20.r04` · **Parent:** `M3.20` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Crash during provider/stream continuation,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.07.
**When** выполнен ограниченный результат `M3.20.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Crash during provider/stream continuation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-027 / M3.07.r01, 4-041 / M3.07.r02, 4-042 / M3.07.r03, 4-053 / M3.07.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 548](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.63: Resume сохраняет per-execution attempt limit.

**ID:** `4-063` · **Legacy:** `M3.09.r02` · **Parent:** `M3.09` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Resume сохраняет per-execution attempt limit,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.09.r01.
**When** выполнен ограниченный результат `M3.09.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Resume сохраняет per-execution attempt limit.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-058 / M3.09.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 509](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.64: Completed compaction moves instruction epoch.

**ID:** `4-064` · **Legacy:** `M3.14.r01` · **Parent:** `M3.14` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Completed compaction moves instruction epoch,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.12,M3.15.
**When** выполнен ограниченный результат `M3.14.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** В переходе epoch учитывать успешную публикацию checkpoint сжатия в Session.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03, 4-019 / M3.12.r04, 4-036 / M3.15.r01, 4-047 / M3.15.r02, 4-055 / M3.15.r03, 4-059 / M3.15.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 524](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.65: Compaction control conflict/cancel/result.

**ID:** `4-065` · **Legacy:** `M3.17.r02` · **Parent:** `M3.17` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Compaction control conflict/cancel/result,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.15.
**When** выполнен ограниченный результат `M3.17.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Проверять pending, конфликт, отмену и фактический терминальный результат control через службу сжатия; отдельно от одного admission.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-036 / M3.15.r01, 4-047 / M3.15.r02, 4-055 / M3.15.r03, 4-059 / M3.15.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 536](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.66: Crash/restart host and reconcile duplicate effects/attempt limit.

**ID:** `4-066` · **Legacy:** `M3.20.r06` · **Parent:** `M3.20` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Crash/restart host and reconcile duplicate effects/attempt limit,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.20.r01–M3.20.r05.
**When** выполнен ограниченный результат `M3.20.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Crash/restart host and reconcile duplicate effects/attempt limit.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-022 / M3.20.r01, 4-039 / M3.20.r02, 4-061 / M3.20.r03, 4-062 / M3.20.r04, 4-057 / M3.20.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 550](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.67: Exhausted limit terminalizes; repeat effects explicitly at-least-once.

**ID:** `4-067` · **Legacy:** `M3.09.r03` · **Parent:** `M3.09` · **FR:** FR5 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Exhausted limit terminalizes; repeat effects explicitly at-least-once,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.09.r02.
**When** выполнен ограниченный результат `M3.09.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Exhausted limit terminalizes; repeat effects explicitly at-least-once.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-063 / M3.09.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 510](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.68: Pending control priority and delivery ordering.

**ID:** `4-068` · **Legacy:** `M3.17.r03` · **Parent:** `M3.17` · **FR:** FR2 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Pending control priority and delivery ordering,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.17.r01–M3.17.r02.
**When** выполнен ограниченный результат `M3.17.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Проверять доставку реального compaction control и упорядочение с другими ожидающими элементами.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-060 / M3.17.r01, 4-065 / M3.17.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 537](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.69: Ограниченное восстановление после переполнения контекста.

**ID:** `4-069` · **Legacy:** `M3.16.r01` · **Parent:** `M3.16` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Ограниченное восстановление после переполнения контекста,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.06–09,M3.15.
**When** выполнен ограниченный результат `M3.16.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** На целевом профиле отдельно проверить бюджет логического восстановления и физические запросы укороченной истории при сжатии; установить границы по OpenCode 2.3.2.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-003 / M3.06.r01, 4-010 / M3.06.r02, 4-011 / M3.06.r03, 4-016 / M3.06.r04, 4-027 / M3.07.r01, 4-041 / M3.07.r02, 4-042 / M3.07.r03, 4-053 / M3.07.r04, 4-028 / M3.08.r01, 4-043 / M3.08.r02, 4-054 / M3.08.r03, 4-058 / M3.09.r01, 4-063 / M3.09.r02, 4-067 / M3.09.r03, 4-036 / M3.15.r01, 4-047 / M3.15.r02, 4-055 / M3.15.r03, 4-059 / M3.15.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 532](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.70: Rejection/interruption paths have bounded terminal state.

**ID:** `4-070` · **Legacy:** `M3.16.r02` · **Parent:** `M3.16` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Rejection/interruption paths have bounded terminal state,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.16.r01.
**When** выполнен ограниченный результат `M3.16.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сверять пределы и учёт ошибок/прерываний с целевым механизмом маршрута версии 2.3.2.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-069 / M3.16.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 533](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.71: Usage/checkpoint survives rebuild.

**ID:** `4-071` · **Legacy:** `M3.16.r03` · **Parent:** `M3.16` · **FR:** FR4 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Usage/checkpoint survives rebuild,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.16.r01.
**When** выполнен ограниченный результат `M3.16.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сверять usage и checkpoint после восстановления с реальными результатами целевого маршрута.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-069 / M3.16.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 534](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

### Story 4.72: Closure: R3 corpus, Instructions/compaction/controls/jobs, profiles, regression, review and act.

**ID:** `4-072` · **Legacy:** `M3.21.r01` · **Parent:** `M3.21` · **FR:** FR2, FR3, FR4, FR5, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Closure: R3 corpus, Instructions/compaction/controls/jobs, profiles, regression, review and act,
So that пользователь сохраняет правильные inbox, контекст, продолжение и recovery при steering, restart и compaction.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3.01–20.
**When** выполнен ограниченный результат `M3.21.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Включить подтверждённые механизмы trigger/endpoint и все зависимые результаты в итоговый корпус.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 4-001 / M3.01.r01, 4-005 / M3.01.r02, 4-006 / M3.01.r03, 4-014 / M3.02.r01, 4-023 / M3.02.r02, 4-024 / M3.02.r03, 4-015 / M3.03.r01, 4-025 / M3.03.r02, 4-026 / M3.03.r03, 4-040 / M3.04.r01, 4-050 / M3.04.r02, 4-051 / M3.04.r03, 4-052 / M3.04.r04, 4-002 / M3.05.r01, 4-007 / M3.05.r02, 4-008 / M3.05.r03, 4-009 / M3.05.r04, 4-003 / M3.06.r01, 4-010 / M3.06.r02, 4-011 / M3.06.r03, 4-016 / M3.06.r04, 4-027 / M3.07.r01, 4-041 / M3.07.r02, 4-042 / M3.07.r03, 4-053 / M3.07.r04, 4-028 / M3.08.r01, 4-043 / M3.08.r02, 4-054 / M3.08.r03, 4-058 / M3.09.r01, 4-063 / M3.09.r02, 4-067 / M3.09.r03, 4-017 / M3.10.r01, 4-029 / M3.10.r02, 4-030 / M3.10.r03, 4-018 / M3.11.r01, 4-031 / M3.11.r02, 4-044 / M3.11.r03, 4-004 / M3.12.r01, 4-012 / M3.12.r02, 4-013 / M3.12.r03, 4-019 / M3.12.r04, 4-032 / M3.13.r01, 4-045 / M3.13.r02, 4-046 / M3.13.r03, 4-064 / M3.14.r01, 4-033 / M3.14.r02, 4-034 / M3.14.r03, 4-035 / M3.14.r04, 4-036 / M3.15.r01, 4-047 / M3.15.r02, 4-055 / M3.15.r03, 4-059 / M3.15.r04, 4-069 / M3.16.r01, 4-070 / M3.16.r02, 4-071 / M3.16.r03, 4-060 / M3.17.r01, 4-065 / M3.17.r02, 4-068 / M3.17.r03, 4-020 / M3.18.r01, 4-037 / M3.18.r02, 4-048 / M3.18.r03, 4-021 / M3.19.r01, 4-038 / M3.19.r02, 4-049 / M3.19.r03, 4-056 / M3.19.r04, 4-022 / M3.20.r01, 4-039 / M3.20.r02, 4-061 / M3.20.r03, 4-062 / M3.20.r04, 4-057 / M3.20.r05, 4-066 / M3.20.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 551](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/session_execution.rs`, `rust/target/continuation-worktree/rust/cli/src/session_step.rs`, `rust/target/continuation-worktree/rust/cli/src/instructions.rs`.

## Epic 5: Агент изменяет проект и переживает сбои команд

Пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Legacy phase:** `M4`. **Историй:** 52. **FR:** FR12, FR13, FR14, FR23. Все NFR обязательны в относящемся scope.

### Story 5.1: List директории: элементы и порядок совпали; результат и эффекты совпадают с reference.

**ID:** `5-001` · **Legacy:** `M4.01.r01` · **Parent:** `M4.01` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want List директории: элементы и порядок совпали; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.01.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** List директории: элементы и порядок совпали; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 562](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.2: Чтение отсутствующего файла: та же ошибка без записи; результат и эффекты совпадают с reference.

**ID:** `5-002` · **Legacy:** `M4.01.r02` · **Parent:** `M4.01` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Чтение отсутствующего файла: та же ошибка без записи; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.01.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Чтение отсутствующего файла: та же ошибка без записи; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 563](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.3: Один encoding/MIME case из inventory: те же bytes/text; результат и эффекты совпадают с reference.

**ID:** `5-003` · **Legacy:** `M4.01.r03` · **Parent:** `M4.01` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Один encoding/MIME case из inventory: те же bytes/text; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.01.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один encoding/MIME case из inventory: те же bytes/text; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 564](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.4: Большой файл: точные границы чтения/вывода; результат и эффекты совпадают с reference.

**ID:** `5-004` · **Legacy:** `M4.01.r04` · **Parent:** `M4.01` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Большой файл: точные границы чтения/вывода; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.01.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Большой файл: точные границы чтения/вывода; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 565](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.5: cwd команды совпадает с заданным каталогом; результат и эффекты совпадают с reference.

**ID:** `5-005` · **Legacy:** `M4.05.r01` · **Parent:** `M4.05` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want cwd команды совпадает с заданным каталогом; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.05.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** cwd команды совпадает с заданным каталогом; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 566](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.6: env override и unset наблюдаются в дочернем процессе; результат и эффекты совпадают с reference.

**ID:** `5-006` · **Legacy:** `M4.05.r02` · **Parent:** `M4.05` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want env override и unset наблюдаются в дочернем процессе; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.05.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** env override и unset наблюдаются в дочернем процессе; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 567](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.7: stdin EOF и ввод данных дают ожидаемый выход; результат и эффекты совпадают с reference.

**ID:** `5-007` · **Legacy:** `M4.05.r03` · **Parent:** `M4.05` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want stdin EOF и ввод данных дают ожидаемый выход; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.05.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** stdin EOF и ввод данных дают ожидаемый выход; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 568](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.8: Раздельные stdout/stderr pipes сохраняют потоки; результат и эффекты совпадают с reference.

**ID:** `5-008` · **Legacy:** `M4.05.r04` · **Parent:** `M4.05` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Раздельные stdout/stderr pipes сохраняют потоки; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.05.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Раздельные stdout/stderr pipes сохраняют потоки; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 569](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.9: Exit/signal дочерней команды, следующий запрос к агенту успешен; результат и эффекты совпадают с reference.

**ID:** `5-009` · **Legacy:** `M4.05.r05` · **Parent:** `M4.05` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Exit/signal дочерней команды, следующий запрос к агенту успешен; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.05.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Exit/signal дочерней команды, следующий запрос к агенту успешен; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 570](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.10: Вызов bash из реального агента/TUI и потоковый вывод; результат и эффекты совпадают с reference.

**ID:** `5-010` · **Legacy:** `M4.05.r06` · **Parent:** `M4.05` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Вызов bash из реального агента/TUI и потоковый вывод; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.05.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Вызов bash из реального агента/TUI и потоковый вывод; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 571](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.11: Timeout/cancel: переиспользовать принятые a/b, проверить только ещё открытые границы; результат и эффекты совпадают с reference.

**ID:** `5-011` · **Legacy:** `M4.05.r07` · **Parent:** `M4.05` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Timeout/cancel: переиспользовать принятые a/b, проверить только ещё открытые границы; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.05.r07` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Timeout/cancel: переиспользовать принятые a/b, проверить только ещё открытые границы; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 572](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.12: Завершить сохранённый M4.07.c2: shell allow/deny и побочный эффект; результат и эффекты совпадают с reference.

**ID:** `5-012` · **Legacy:** `M4.07.r01` · **Parent:** `M4.07` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Завершить сохранённый M4.07.c2: shell allow/deny и побочный эффект; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41, M0.57.
**When** выполнен ограниченный результат `M4.07.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Завершить сохранённый M4.07.c2: shell allow/deny и побочный эффект; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.41, M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 578](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.13: Оставшиеся c3 gates: один tool/decision case по inventory; результат и эффекты совпадают с reference.

**ID:** `5-013` · **Legacy:** `M4.07.r02` · **Parent:** `M4.07` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Оставшиеся c3 gates: один tool/decision case по inventory; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41, M0.57.
**When** выполнен ограниченный результат `M4.07.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Оставшиеся c3 gates: один tool/decision case по inventory; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.41, M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 579](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.14: Сохранённое разрешение применяется в нужной области; результат и эффекты совпадают с reference.

**ID:** `5-014` · **Legacy:** `M4.07.r03` · **Parent:** `M4.07` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Сохранённое разрешение применяется в нужной области; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41, M0.57.
**When** выполнен ограниченный результат `M4.07.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сохранённое разрешение применяется в нужной области; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.41, M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 580](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.15: Отмена pending запроса предотвращает запуск инструмента; результат и эффекты совпадают с reference.

**ID:** `5-015` · **Legacy:** `M4.07.r04` · **Parent:** `M4.07` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Отмена pending запроса предотвращает запуск инструмента; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41, M0.57.
**When** выполнен ограниченный результат `M4.07.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отмена pending запроса предотвращает запуск инструмента; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.41, M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 581](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.16: Запись в разрешённый root проходит; результат и эффекты совпадают с reference.

**ID:** `5-016` · **Legacy:** `M4.08.r01` · **Parent:** `M4.08` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Запись в разрешённый root проходит; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.08.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Запись в разрешённый root проходит; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 582](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.17: Traversal за root отклонён без эффекта; результат и эффекты совпадают с reference.

**ID:** `5-017` · **Legacy:** `M4.08.r02` · **Parent:** `M4.08` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Traversal за root отклонён без эффекта; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.08.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Traversal за root отклонён без эффекта; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 583](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.18: Symlink за root отклонён без эффекта; результат и эффекты совпадают с reference.

**ID:** `5-018` · **Legacy:** `M4.08.r03` · **Parent:** `M4.08` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Symlink за root отклонён без эффекта; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.08.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Symlink за root отклонён без эффекта; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 584](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.19: Один baseline boundary case вложенного пути воспроизведён; результат и эффекты совпадают с reference.

**ID:** `5-019` · **Legacy:** `M4.08.r04` · **Parent:** `M4.08` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Один baseline boundary case вложенного пути воспроизведён; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.08.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один baseline boundary case вложенного пути воспроизведён; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 585](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.20: Доступ к разрешённому loopback endpoint; результат и эффекты совпадают с reference.

**ID:** `5-020` · **Legacy:** `M4.09.r01` · **Parent:** `M4.09` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Доступ к разрешённому loopback endpoint; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.
**When** выполнен ограниченный результат `M4.09.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Доступ к разрешённому loopback endpoint; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.58.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 586](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.21: Запрещённый endpoint недоступен через relay; результат и эффекты совпадают с reference.

**ID:** `5-021` · **Legacy:** `M4.09.r02` · **Parent:** `M4.09` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Запрещённый endpoint недоступен через relay; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.
**When** выполнен ограниченный результат `M4.09.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Запрещённый endpoint недоступен через relay; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.58.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 587](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.22: Proxy применяет тот же запрет; результат и эффекты совпадают с reference.

**ID:** `5-022` · **Legacy:** `M4.09.r03` · **Parent:** `M4.09` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Proxy применяет тот же запрет; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.
**When** выполнен ограниченный результат `M4.09.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Proxy применяет тот же запрет; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.58.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 588](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.23: Redirect не обходит заданную policy; результат и эффекты совпадают с reference.

**ID:** `5-023` · **Legacy:** `M4.09.r04` · **Parent:** `M4.09` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Redirect не обходит заданную policy; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.58.
**When** выполнен ограниченный результат `M4.09.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Redirect не обходит заданную policy; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.58.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 589](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.24: Разрешённый env передан только нужному subprocess; результат и эффекты совпадают с reference.

**ID:** `5-024` · **Legacy:** `M4.11.r01` · **Parent:** `M4.11` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Разрешённый env передан только нужному subprocess; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.11.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Разрешённый env передан только нужному subprocess; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 594](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.25: Запрещённый credential/env не передан; результат и эффекты совпадают с reference.

**ID:** `5-025` · **Legacy:** `M4.11.r02` · **Parent:** `M4.11` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Запрещённый credential/env не передан; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.11.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Запрещённый credential/env не передан; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 595](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.26: Secret redaction в stdout/error/public diagnostics; результат и эффекты совпадают с reference.

**ID:** `5-026` · **Legacy:** `M4.11.r03` · **Parent:** `M4.11` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Secret redaction в stdout/error/public diagnostics; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.11.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Secret redaction в stdout/error/public diagnostics; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 596](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.27: Snapshot фиксирует отслеживаемое рабочее состояние; результат и эффекты совпадают с reference.

**ID:** `5-027` · **Legacy:** `M4.13.r01` · **Parent:** `M4.13` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Snapshot фиксирует отслеживаемое рабочее состояние; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.13.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Snapshot фиксирует отслеживаемое рабочее состояние; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 601](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.28: Исключённые файлы/секреты не попадают в snapshot; результат и эффекты совпадают с reference.

**ID:** `5-028` · **Legacy:** `M4.13.r02` · **Parent:** `M4.13` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Исключённые файлы/секреты не попадают в snapshot; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.13.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Исключённые файлы/секреты не попадают в snapshot; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 602](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.29: Diff после одной правки соответствует baseline; результат и эффекты совпадают с reference.

**ID:** `5-029` · **Legacy:** `M4.13.r03` · **Parent:** `M4.13` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Diff после одной правки соответствует baseline; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.57.
**When** выполнен ограниченный результат `M4.13.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Diff после одной правки соответствует baseline; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.57.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 603](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.30: Spawn возвращает стабильный ID процесса; результат и эффекты совпадают с reference.

**ID:** `5-030` · **Legacy:** `M4.06.r01` · **Parent:** `M4.06` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Spawn возвращает стабильный ID процесса; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.06.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Spawn возвращает стабильный ID процесса; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 573](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.31: Status отражает running и terminal состояние; результат и эффекты совпадают с reference.

**ID:** `5-031` · **Legacy:** `M4.06.r02` · **Parent:** `M4.06` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Status отражает running и terminal состояние; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.06.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Status отражает running и terminal состояние; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 574](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.32: Read возвращает нужный участок вывода; результат и эффекты совпадают с reference.

**ID:** `5-032` · **Legacy:** `M4.06.r03` · **Parent:** `M4.06` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Read возвращает нужный участок вывода; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.06.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Read возвращает нужный участок вывода; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 575](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.33: Stop завершает принадлежащих потомков; результат и эффекты совпадают с reference.

**ID:** `5-033` · **Legacy:** `M4.06.r04` · **Parent:** `M4.06` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Stop завершает принадлежащих потомков; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.06.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stop завершает принадлежащих потомков; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 576](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.34: Повторный stop и неизвестный ID дают baseline исход; результат и эффекты совпадают с reference.

**ID:** `5-034` · **Legacy:** `M4.06.r05` · **Parent:** `M4.06` · **FR:** FR13 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Повторный stop и неизвестный ID дают baseline исход; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.06.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Повторный stop и неизвестный ID дают baseline исход; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 577](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.35: Provider allow/deny на controlled endpoint; результат и эффекты совпадают с reference.

**ID:** `5-035` · **Legacy:** `M4.10.r01` · **Parent:** `M4.10` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Provider allow/deny на controlled endpoint; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.09.
**When** выполнен ограниченный результат `M4.10.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Provider allow/deny на controlled endpoint; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 590](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.36: MCP allow/deny на controlled endpoint; результат и эффекты совпадают с reference.

**ID:** `5-036` · **Legacy:** `M4.10.r02` · **Parent:** `M4.10` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want MCP allow/deny на controlled endpoint; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.09.
**When** выполнен ограниченный результат `M4.10.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** MCP allow/deny на controlled endpoint; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 591](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.37: Отмена provider закрывает соединение; результат и эффекты совпадают с reference.

**ID:** `5-037` · **Legacy:** `M4.10.r03` · **Parent:** `M4.10` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Отмена provider закрывает соединение; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.09.
**When** выполнен ограниченный результат `M4.10.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отмена provider закрывает соединение; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 592](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.38: Отмена MCP закрывает соединение; результат и эффекты совпадают с reference.

**ID:** `5-038` · **Legacy:** `M4.10.r04` · **Parent:** `M4.10` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Отмена MCP закрывает соединение; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.09.
**When** выполнен ограниченный результат `M4.10.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отмена MCP закрывает соединение; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 593](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.39: Time limit завершает процесс, агент отвечает дальше; результат и эффекты совпадают с reference.

**ID:** `5-039` · **Legacy:** `M4.12.r01` · **Parent:** `M4.12` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Time limit завершает процесс, агент отвечает дальше; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.12.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Time limit завершает процесс, агент отвечает дальше; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 597](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.40: Output limit сохраняет объявленный truncation marker; результат и эффекты совпадают с reference.

**ID:** `5-040` · **Legacy:** `M4.12.r02` · **Parent:** `M4.12` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Output limit сохраняет объявленный truncation marker; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.12.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Output limit сохраняет объявленный truncation marker; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 598](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.41: Process limit отклоняет превышение без orphan; результат и эффекты совпадают с reference.

**ID:** `5-041` · **Legacy:** `M4.12.r03` · **Parent:** `M4.12` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Process limit отклоняет превышение без orphan; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.12.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Process limit отклоняет превышение без orphan; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 599](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.42: Отмена при заполненном pipe завершается без зависания; результат и эффекты совпадают с reference.

**ID:** `5-042` · **Legacy:** `M4.12.r04` · **Parent:** `M4.12` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Отмена при заполненном pipe завершается без зависания; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.05.
**When** выполнен ограниченный результат `M4.12.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отмена при заполненном pipe завершается без зависания; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 600](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.43: Revert восстанавливает изменённый файл; результат и эффекты совпадают с reference.

**ID:** `5-043` · **Legacy:** `M4.14.r01` · **Parent:** `M4.14` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Revert восстанавливает изменённый файл; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.13, M3.14.
**When** выполнен ограниченный результат `M4.14.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Revert восстанавливает изменённый файл; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03.
**Остальные source gates:** M3.14.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 604](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.44: Revert восстанавливает добавление/удаление; результат и эффекты совпадают с reference.

**ID:** `5-044` · **Legacy:** `M4.14.r02` · **Parent:** `M4.14` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Revert восстанавливает добавление/удаление; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.13, M3.14.
**When** выполнен ограниченный результат `M4.14.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Revert восстанавливает добавление/удаление; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03.
**Остальные source gates:** M3.14.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 605](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.45: Session revert и Instructions epoch согласованы; результат и эффекты совпадают с reference.

**ID:** `5-045` · **Legacy:** `M4.14.r03` · **Parent:** `M4.14` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Session revert и Instructions epoch согласованы; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.13, M3.14.
**When** выполнен ограниченный результат `M4.14.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Session revert и Instructions epoch согласованы; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03.
**Остальные source gates:** M3.14.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 606](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.46: Отказ/отмена revert не выдаёт ложный success; результат и эффекты совпадают с reference.

**ID:** `5-046` · **Legacy:** `M4.14.r04` · **Parent:** `M4.14` · **FR:** FR12 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Отказ/отмена revert не выдаёт ложный success; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.13, M3.14.
**When** выполнен ограниченный результат `M4.14.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отказ/отмена revert не выдаёт ложный success; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03.
**Остальные source gates:** M3.14.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 607](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.47: Агент читает и меняет один тестовый проект; результат и эффекты совпадают с reference.

**ID:** `5-047` · **Legacy:** `M4.15.r01` · **Parent:** `M4.15` · **FR:** FR12, FR13, FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Агент читает и меняет один тестовый проект; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.01–14.
**When** выполнен ограниченный результат `M4.15.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Агент читает и меняет один тестовый проект; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-001 / M4.01.r01, 5-002 / M4.01.r02, 5-003 / M4.01.r03, 5-004 / M4.01.r04, 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07, 5-030 / M4.06.r01, 5-031 / M4.06.r02, 5-032 / M4.06.r03, 5-033 / M4.06.r04, 5-034 / M4.06.r05, 5-012 / M4.07.r01, 5-013 / M4.07.r02, 5-014 / M4.07.r03, 5-015 / M4.07.r04, 5-016 / M4.08.r01, 5-017 / M4.08.r02, 5-018 / M4.08.r03, 5-019 / M4.08.r04, 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04, 5-035 / M4.10.r01, 5-036 / M4.10.r02, 5-037 / M4.10.r03, 5-038 / M4.10.r04, 5-024 / M4.11.r01, 5-025 / M4.11.r02, 5-026 / M4.11.r03, 5-039 / M4.12.r01, 5-040 / M4.12.r02, 5-041 / M4.12.r03, 5-042 / M4.12.r04, 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03, 5-043 / M4.14.r01, 5-044 / M4.14.r02, 5-045 / M4.14.r03, 5-046 / M4.14.r04.
**Остальные source gates:** M4.02, M4.03, M4.04.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 608](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.48: Агент запускает проверку внесённой правки; результат и эффекты совпадают с reference.

**ID:** `5-048` · **Legacy:** `M4.15.r02` · **Parent:** `M4.15` · **FR:** FR12, FR13, FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Агент запускает проверку внесённой правки; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.01–14.
**When** выполнен ограниченный результат `M4.15.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Агент запускает проверку внесённой правки; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-001 / M4.01.r01, 5-002 / M4.01.r02, 5-003 / M4.01.r03, 5-004 / M4.01.r04, 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07, 5-030 / M4.06.r01, 5-031 / M4.06.r02, 5-032 / M4.06.r03, 5-033 / M4.06.r04, 5-034 / M4.06.r05, 5-012 / M4.07.r01, 5-013 / M4.07.r02, 5-014 / M4.07.r03, 5-015 / M4.07.r04, 5-016 / M4.08.r01, 5-017 / M4.08.r02, 5-018 / M4.08.r03, 5-019 / M4.08.r04, 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04, 5-035 / M4.10.r01, 5-036 / M4.10.r02, 5-037 / M4.10.r03, 5-038 / M4.10.r04, 5-024 / M4.11.r01, 5-025 / M4.11.r02, 5-026 / M4.11.r03, 5-039 / M4.12.r01, 5-040 / M4.12.r02, 5-041 / M4.12.r03, 5-042 / M4.12.r04, 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03, 5-043 / M4.14.r01, 5-044 / M4.14.r02, 5-045 / M4.14.r03, 5-046 / M4.14.r04.
**Остальные source gates:** M4.02, M4.03, M4.04.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 609](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.49: Denial запрещённого изменения сохраняет файлы; результат и эффекты совпадают с reference.

**ID:** `5-049` · **Legacy:** `M4.15.r03` · **Parent:** `M4.15` · **FR:** FR12, FR13, FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Denial запрещённого изменения сохраняет файлы; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.01–14.
**When** выполнен ограниченный результат `M4.15.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Denial запрещённого изменения сохраняет файлы; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-001 / M4.01.r01, 5-002 / M4.01.r02, 5-003 / M4.01.r03, 5-004 / M4.01.r04, 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07, 5-030 / M4.06.r01, 5-031 / M4.06.r02, 5-032 / M4.06.r03, 5-033 / M4.06.r04, 5-034 / M4.06.r05, 5-012 / M4.07.r01, 5-013 / M4.07.r02, 5-014 / M4.07.r03, 5-015 / M4.07.r04, 5-016 / M4.08.r01, 5-017 / M4.08.r02, 5-018 / M4.08.r03, 5-019 / M4.08.r04, 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04, 5-035 / M4.10.r01, 5-036 / M4.10.r02, 5-037 / M4.10.r03, 5-038 / M4.10.r04, 5-024 / M4.11.r01, 5-025 / M4.11.r02, 5-026 / M4.11.r03, 5-039 / M4.12.r01, 5-040 / M4.12.r02, 5-041 / M4.12.r03, 5-042 / M4.12.r04, 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03, 5-043 / M4.14.r01, 5-044 / M4.14.r02, 5-045 / M4.14.r03, 5-046 / M4.14.r04.
**Остальные source gates:** M4.02, M4.03, M4.04.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 610](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.50: Завершение задачи не оставляет принадлежащих процессов; результат и эффекты совпадают с reference.

**ID:** `5-050` · **Legacy:** `M4.15.r04` · **Parent:** `M4.15` · **FR:** FR12, FR13, FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Завершение задачи не оставляет принадлежащих процессов; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.01–14.
**When** выполнен ограниченный результат `M4.15.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Завершение задачи не оставляет принадлежащих процессов; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-001 / M4.01.r01, 5-002 / M4.01.r02, 5-003 / M4.01.r03, 5-004 / M4.01.r04, 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07, 5-030 / M4.06.r01, 5-031 / M4.06.r02, 5-032 / M4.06.r03, 5-033 / M4.06.r04, 5-034 / M4.06.r05, 5-012 / M4.07.r01, 5-013 / M4.07.r02, 5-014 / M4.07.r03, 5-015 / M4.07.r04, 5-016 / M4.08.r01, 5-017 / M4.08.r02, 5-018 / M4.08.r03, 5-019 / M4.08.r04, 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04, 5-035 / M4.10.r01, 5-036 / M4.10.r02, 5-037 / M4.10.r03, 5-038 / M4.10.r04, 5-024 / M4.11.r01, 5-025 / M4.11.r02, 5-026 / M4.11.r03, 5-039 / M4.12.r01, 5-040 / M4.12.r02, 5-041 / M4.12.r03, 5-042 / M4.12.r04, 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03, 5-043 / M4.14.r01, 5-044 / M4.14.r02, 5-045 / M4.14.r03, 5-046 / M4.14.r04.
**Остальные source gates:** M4.02, M4.03, M4.04.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 611](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.51: Сверить все обязательные positive/negative IDs M0-R6 с принятыми результатами; результат и эффекты совпадают с reference.

**ID:** `5-051` · **Legacy:** `M4.16.r01` · **Parent:** `M4.16` · **FR:** FR12, FR13, FR14, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Сверить все обязательные positive/negative IDs M0-R6 с принятыми результатами; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.01–15.
**When** выполнен ограниченный результат `M4.16.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сверить все обязательные positive/negative IDs M0-R6 с принятыми результатами; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-001 / M4.01.r01, 5-002 / M4.01.r02, 5-003 / M4.01.r03, 5-004 / M4.01.r04, 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07, 5-030 / M4.06.r01, 5-031 / M4.06.r02, 5-032 / M4.06.r03, 5-033 / M4.06.r04, 5-034 / M4.06.r05, 5-012 / M4.07.r01, 5-013 / M4.07.r02, 5-014 / M4.07.r03, 5-015 / M4.07.r04, 5-016 / M4.08.r01, 5-017 / M4.08.r02, 5-018 / M4.08.r03, 5-019 / M4.08.r04, 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04, 5-035 / M4.10.r01, 5-036 / M4.10.r02, 5-037 / M4.10.r03, 5-038 / M4.10.r04, 5-024 / M4.11.r01, 5-025 / M4.11.r02, 5-026 / M4.11.r03, 5-039 / M4.12.r01, 5-040 / M4.12.r02, 5-041 / M4.12.r03, 5-042 / M4.12.r04, 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03, 5-043 / M4.14.r01, 5-044 / M4.14.r02, 5-045 / M4.14.r03, 5-046 / M4.14.r04, 5-047 / M4.15.r01, 5-048 / M4.15.r02, 5-049 / M4.15.r03, 5-050 / M4.15.r04.
**Остальные source gates:** M4.02, M4.03, M4.04.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 612](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

### Story 5.52: Выполнить общий exit gate и записать акт с границами arbitrary JS/owned processes; результат и эффекты совпадают с reference.

**ID:** `5-052` · **Legacy:** `M4.16.r02` · **Parent:** `M4.16` · **FR:** FR12, FR13, FR14, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Выполнить общий exit gate и записать акт с границами arbitrary JS/owned processes; результат и эффекты совпадают с reference,
So that пользователь получает согласованные инструменты проекта, permissions и policy; crash команды не завершает агент.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.01–15.
**When** выполнен ограниченный результат `M4.16.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Выполнить общий exit gate и записать акт с границами arbitrary JS/owned processes; результат и эффекты совпадают с reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 5-001 / M4.01.r01, 5-002 / M4.01.r02, 5-003 / M4.01.r03, 5-004 / M4.01.r04, 5-005 / M4.05.r01, 5-006 / M4.05.r02, 5-007 / M4.05.r03, 5-008 / M4.05.r04, 5-009 / M4.05.r05, 5-010 / M4.05.r06, 5-011 / M4.05.r07, 5-030 / M4.06.r01, 5-031 / M4.06.r02, 5-032 / M4.06.r03, 5-033 / M4.06.r04, 5-034 / M4.06.r05, 5-012 / M4.07.r01, 5-013 / M4.07.r02, 5-014 / M4.07.r03, 5-015 / M4.07.r04, 5-016 / M4.08.r01, 5-017 / M4.08.r02, 5-018 / M4.08.r03, 5-019 / M4.08.r04, 5-020 / M4.09.r01, 5-021 / M4.09.r02, 5-022 / M4.09.r03, 5-023 / M4.09.r04, 5-035 / M4.10.r01, 5-036 / M4.10.r02, 5-037 / M4.10.r03, 5-038 / M4.10.r04, 5-024 / M4.11.r01, 5-025 / M4.11.r02, 5-026 / M4.11.r03, 5-039 / M4.12.r01, 5-040 / M4.12.r02, 5-041 / M4.12.r03, 5-042 / M4.12.r04, 5-027 / M4.13.r01, 5-028 / M4.13.r02, 5-029 / M4.13.r03, 5-043 / M4.14.r01, 5-044 / M4.14.r02, 5-045 / M4.14.r03, 5-046 / M4.14.r04, 5-047 / M4.15.r01, 5-048 / M4.15.r02, 5-049 / M4.15.r03, 5-050 / M4.15.r04.
**Остальные source gates:** M4.02, M4.03, M4.04.
**Источник:** [specs/rust-atomic-plan-m0-m4.md, строка 613](../../specs/rust-atomic-plan-m0-m4.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent/`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`.

## Epic 6: Поддерживаемые модели и плагины доступны без переписывания

Пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

[Активные мини-эпики](../specs/epic-6/README.md) · [Состав M5](../specs/epic-6/scope.md). Ниже сохранены исходные истории. Актуальные статусы указаны в [журнале](../implementation-artifacts/epic-6-execution.json).

**Legacy phase:** `M5`. **Историй:** 63. **FR:** FR6, FR7, FR9, FR10, FR11, FR20, FR23, FR24, FR25. Все NFR обязательны в относящемся scope.

### Story 6.1: Merge provider config/defaults

**ID:** `6-001` · **Legacy:** `M5.01.r01` · **Parent:** `M5.01` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Merge provider config/defaults,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32.
**When** выполнен ограниченный результат `M5.01.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Значения и приоритет источников равны M0.32 reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.32.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 17](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.2: Login hook success

**ID:** `6-002` · **Legacy:** `M5.02.r01` · **Parent:** `M5.02` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Login hook success,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.32, M4 policy.
**When** выполнен ограниченный результат `M5.02.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Контрактный login завершает тот же переход состояния.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.32.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 21](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.3: Manifest native protocol IDs и требуемых capabilities

**ID:** `6-003` · **Legacy:** `M5.03.r000` · **Parent:** `M5.03` · **FR:** FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest native protocol IDs и требуемых capabilities,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.
**When** выполнен ограниченный результат `M5.03.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Зафиксирован полный M0.33 перечень protocol ID × text/tools/usage/cache/reasoning/continuation/errors; каждый атом снабжён source case ID.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.33.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 26](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.4: Manifest JS AI SDK provider IDs × model/stream/abort/resource/errors

**ID:** `6-004` · **Legacy:** `M5.04.r000` · **Parent:** `M5.04` · **FR:** FR6, FR10 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest JS AI SDK provider IDs × model/stream/abort/resource/errors,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.33.
**When** выполнен ограниченный результат `M5.04.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Источники — M0.33 и реально поддерживаемые SDK; versions pinned.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.33.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 32](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.5: Manifest каждого inline media route из M0.34

**ID:** `6-005` · **Legacy:** `M5.05.r000` · **Parent:** `M5.05` · **FR:** FR11 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest каждого inline media route из M0.34,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.34.
**When** выполнен ограниченный результат `M5.05.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Заморожены route/model/body/result/error case IDs.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.34.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 38](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.6: Manifest streaming media routes

**ID:** `6-006` · **Legacy:** `M5.06.r000` · **Parent:** `M5.06` · **FR:** FR11 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest streaming media routes,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.34.
**When** выполнен ограниченный результат `M5.06.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Есть конечные cases framing/decoder/end/cancel/error.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.34.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 41](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.7: Manifest queued media routes и состояния

**ID:** `6-007` · **Legacy:** `M5.07.r000` · **Parent:** `M5.07` · **FR:** FR11 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest queued media routes и состояния,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.34.
**When** выполнен ограниченный результат `M5.07.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** M0.34 submit/poll/resume/cancel/terminal error cases перечислены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.34.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 46](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.8: Package plugin source

**ID:** `6-008` · **Legacy:** `M5.08.r01` · **Parent:** `M5.08` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Package plugin source,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53–56.
**When** выполнен ограниченный результат `M5.08.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Установка/загрузка по pinned package fixture успешна.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.53, M0.54, M0.55, M0.56.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 50](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.9: Local plugin source

**ID:** `6-009` · **Legacy:** `M5.08.r02` · **Parent:** `M5.08` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Local plugin source,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53–56.
**When** выполнен ограниченный результат `M5.08.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Локальный plugin загружается из того же пути/версии.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.53, M0.54, M0.55, M0.56.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 51](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.10: Git source/ref

**ID:** `6-010` · **Legacy:** `M5.08.r03` · **Parent:** `M5.08` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Git source/ref,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53–56.
**When** выполнен ограниченный результат `M5.08.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Зафиксированный ref разрешается в тот же plugin.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.53, M0.54, M0.55, M0.56.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 52](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.11: Manifest Promise domain/method IDs из M0.53

**ID:** `6-011` · **Legacy:** `M5.09.r000` · **Parent:** `M5.09` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest Promise domain/method IDs из M0.53,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.
**When** выполнен ограниченный результат `M5.09.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Каждая пара domain/method и transform/hook/error cases имеет stable ID.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.53.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 56](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.12: Manifest Effect domain/method/scope IDs

**ID:** `6-012` · **Legacy:** `M5.10.r000` · **Parent:** `M5.10` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest Effect domain/method/scope IDs,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.53.
**When** выполнен ограниченный результат `M5.10.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все M0.53 cases и finalizer expectations записаны.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.53.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 59](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.13: Storage read/write через RPC

**ID:** `6-013` · **Legacy:** `M5.12.r01` · **Parent:** `M5.12` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Storage read/write через RPC,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3 durable state, M1 bridge.
**When** выполнен ограниченный результат `M5.12.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Значения видны plugin, host не открывает product DB.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 66](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.14: RPC callback correlation

**ID:** `6-014` · **Legacy:** `M5.13.r01` · **Parent:** `M5.13` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want RPC callback correlation,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M1 bridge.
**When** выполнен ограниченный результат `M5.13.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один callback получает свой correlation/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 70](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.15: Manifest M0.54 unchanged legacy plugin fixtures × legacy entrypoint

**ID:** `6-015` · **Legacy:** `M5.14.r000` · **Parent:** `M5.14` · **FR:** FR7 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest M0.54 unchanged legacy plugin fixtures × legacy entrypoint,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.54.
**When** выполнен ограниченный результат `M5.14.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все entrypoint IDs и fixture hashes закреплены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.54.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 74](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.16: Manifest baseline MCP transport IDs

**ID:** `6-016` · **Legacy:** `M5.15.r000` · **Parent:** `M5.15` · **FR:** FR24 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest baseline MCP transport IDs,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.31, M0.34.
**When** выполнен ограниченный результат `M5.15.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все transport IDs из M0.31/.34 pinned.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.31, M0.34.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 79](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.17: Skills/commands discovery/precedence

**ID:** `6-017` · **Legacy:** `M5.17.r01` · **Parent:** `M5.17` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Skills/commands discovery/precedence,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.56.
**When** выполнен ограниченный результат `M5.17.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Найден тот же набор и порядок источников.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.56.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 88](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.18: Git worktree create/select

**ID:** `6-018` · **Legacy:** `M5.18.r01` · **Parent:** `M5.18` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Git worktree create/select,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.55, M4.
**When** выполнен ограниченный результат `M5.18.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Создана ожидаемая ветка/worktree на отдельном fixture.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.55.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 93](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.19: Omitted workspaceID

**ID:** `6-019` · **Legacy:** `M5.19.r01` · **Parent:** `M5.19` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Omitted workspaceID,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3 placement.
**When** выполнен ограниченный результат `M5.19.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Сессия остаётся implicit-local.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 98](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.20: Explicit existing placement

**ID:** `6-020` · **Legacy:** `M5.19.r02` · **Parent:** `M5.19` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Explicit existing placement,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3 placement.
**When** выполнен ограниченный результат `M5.19.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Разрешённая Location используется.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 99](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.21: Move

**ID:** `6-021` · **Legacy:** `M5.19.r03` · **Parent:** `M5.19` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Move,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M3 placement.
**When** выполнен ограниченный результат `M5.19.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Move переносит state/cleanup как reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 100](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.22: Manifest websearch/codemode/reference operation IDs из M0.55–56

**ID:** `6-022` · **Legacy:** `M5.20.r000` · **Parent:** `M5.20` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Manifest websearch/codemode/reference operation IDs из M0.55–56,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.55–56.
**When** выполнен ограниченный результат `M5.20.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Каждый public operation/error case закреплён.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.55, M0.56.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 102](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.23: `/goal` registration/discovery

**ID:** `6-023` · **Legacy:** `M5.21.r01` · **Parent:** `M5.21` · **FR:** FR20 · **Статус:** `planned`.

As a пользователь OpenCode,
I want `/goal` registration/discovery,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.59, M3.
**When** выполнен ограниченный результат `M5.21.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Tool/command видно в тех же условиях.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.59.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 105](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.24: Каталог provider/model metadata

**ID:** `6-024` · **Legacy:** `M5.01.r02` · **Parent:** `M5.01` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Каталог provider/model metadata,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.01.r01, M0.32.
**When** выполнен ограниченный результат `M5.01.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один запрос каталога возвращает те же записи/поля.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-001 / M5.01.r01.
**Остальные source gates:** M0.32.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 18](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.25: Token read/write

**ID:** `6-025` · **Legacy:** `M5.02.r02` · **Parent:** `M5.02` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Token read/write,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.02.r01.
**When** выполнен ограниченный результат `M5.02.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Значение доступно нужному запросу; секрет не попадает в public output.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-002 / M5.02.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 22](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.26: Dependency resolution

**ID:** `6-026` · **Legacy:** `M5.08.r04` · **Parent:** `M5.08` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Dependency resolution,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.08.r01–03.
**When** выполнен ограниченный результат `M5.08.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Lock/dependency graph и import результат совпали.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-008 / M5.08.r01, 6-009 / M5.08.r02, 6-010 / M5.08.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 53](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.27: Options defaults/validation

**ID:** `6-027` · **Legacy:** `M5.08.r05` · **Parent:** `M5.08` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Options defaults/validation,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.08.r01–03.
**When** выполнен ограниченный результат `M5.08.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один valid и каждый declared invalid option дают ожидаемый результат.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-008 / M5.08.r01, 6-009 / M5.08.r02, 6-010 / M5.08.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 54](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.28: Storage scan/revision

**ID:** `6-028` · **Legacy:** `M5.12.r02` · **Parent:** `M5.12` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Storage scan/revision,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.12.r01.
**When** выполнен ограниченный результат `M5.12.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Порядок/ревизии совпали.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-013 / M5.12.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 67](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.29: Storage restart readback

**ID:** `6-029` · **Legacy:** `M5.12.r03` · **Parent:** `M5.12` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Storage restart readback,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.12.r01.
**When** выполнен ограниченный результат `M5.12.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Записанное переживает restart.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-013 / M5.12.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 68](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.30: Unauthorized/direct DB access

**ID:** `6-030` · **Legacy:** `M5.12.r04` · **Parent:** `M5.12` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Unauthorized/direct DB access,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.12.r01, M4.
**When** выполнен ограниченный результат `M5.12.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Запрещённый доступ отклонён и не меняет state.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-013 / M5.12.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 69](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.31: Callback cancellation

**ID:** `6-031` · **Legacy:** `M5.13.r02` · **Parent:** `M5.13` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Callback cancellation,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.13.r01.
**When** выполнен ограниченный результат `M5.13.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отмена видна обоим концам и освобождает ожидание.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-014 / M5.13.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 71](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.32: RPC error propagation

**ID:** `6-032` · **Legacy:** `M5.13.r03` · **Parent:** `M5.13` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want RPC error propagation,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.13.r01.
**When** выполнен ограниченный результат `M5.13.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Типизированная ошибка проходит round trip.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-014 / M5.13.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 72](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.33: Reentrant SDK callback

**ID:** `6-033` · **Legacy:** `M5.13.r04` · **Parent:** `M5.13` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reentrant SDK callback,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.13.r01, M3.
**When** выполнен ограниченный результат `M5.13.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Обратный вызов при pending RPC завершается в deadline без deadlock.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-014 / M5.13.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 73](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.34: MCP auth success

**ID:** `6-034` · **Legacy:** `M5.16.r01` · **Parent:** `M5.16` · **FR:** FR24 · **Статус:** `planned`.

As a пользователь OpenCode,
I want MCP auth success,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.15, M4.
**When** выполнен ограниченный результат `M5.16.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Controlled provider выдаёт то же credential state.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-016 / M5.15.r000.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 83](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.35: Parameters

**ID:** `6-035` · **Legacy:** `M5.17.r02` · **Parent:** `M5.17` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Parameters,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.17.r01.
**When** выполнен ограниченный результат `M5.17.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Valid/invalid invocation даёт те же validation outcomes.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-017 / M5.17.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 89](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.36: Rendering

**ID:** `6-036` · **Legacy:** `M5.17.r03` · **Parent:** `M5.17` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Rendering,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.17.r01.
**When** выполнен ограниченный результат `M5.17.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Rendered instruction/command text совпадает.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-017 / M5.17.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 90](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.37: Errors/priority

**ID:** `6-037` · **Legacy:** `M5.17.r05` · **Parent:** `M5.17` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Errors/priority,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.17.r01.
**When** выполнен ограниченный результат `M5.17.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Conflict и failure дают ожидаемые выбор/ошибку.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-017 / M5.17.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 92](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.38: Git diff

**ID:** `6-038` · **Legacy:** `M5.18.r02` · **Parent:** `M5.18` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Git diff,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.18.r01.
**When** выполнен ограниченный результат `M5.18.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Diff совпадает с внесёнными изменениями.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-018 / M5.18.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 94](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.39: Cleanup

**ID:** `6-039` · **Legacy:** `M5.18.r04` · **Parent:** `M5.18` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cleanup,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.18.r01, M4.
**When** выполнен ограниченный результат `M5.18.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Только принадлежащие задаче процессы/ресурсы закрыты.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-018 / M5.18.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 96](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.40: Conflict/failure

**ID:** `6-040` · **Legacy:** `M5.18.r05` · **Parent:** `M5.18` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Conflict/failure,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.18.r01.
**When** выполнен ограниченный результат `M5.18.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Занятая ветка не перезаписывается, исходник сохранён.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-018 / M5.18.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 97](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.41: Cleanup/failure

**ID:** `6-041` · **Legacy:** `M5.19.r04` · **Parent:** `M5.19` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cleanup/failure,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.19.r03, M4.
**When** выполнен ограниченный результат `M5.19.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Ошибка move не теряет session и удаляет только owned state.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-021 / M5.19.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 101](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.42: Goal instructions

**ID:** `6-042` · **Legacy:** `M5.21.r02` · **Parent:** `M5.21` · **FR:** FR20 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Goal instructions,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.21.r01.
**When** выполнен ограниченный результат `M5.21.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Состав/порядок инструкции совпадает.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-023 / M5.21.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 106](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.43: Выбор настроенной модели

**ID:** `6-043` · **Legacy:** `M5.01.r03` · **Parent:** `M5.01` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Выбор настроенной модели,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.01.r01–02.
**When** выполнен ограниченный результат `M5.01.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Та же модель/provider разрешены и выбраны.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-001 / M5.01.r01, 6-024 / M5.01.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 19](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.44: Refresh success

**ID:** `6-044` · **Legacy:** `M5.02.r03` · **Parent:** `M5.02` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Refresh success,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.02.r02.
**When** выполнен ограниченный результат `M5.02.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Истёкший token обновляется как reference.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-025 / M5.02.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 23](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.45: Refresh refusal/expiry

**ID:** `6-045` · **Legacy:** `M5.02.r04` · **Parent:** `M5.02` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Refresh refusal/expiry,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.02.r02.
**When** выполнен ограниченный результат `M5.02.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Ошибка и состояние совпадают; secret redacted.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-025 / M5.02.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 24](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.46: Logout/revocation

**ID:** `6-046` · **Legacy:** `M5.02.r05` · **Parent:** `M5.02` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Logout/revocation,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.02.r02.
**When** выполнен ограниченный результат `M5.02.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Повторный read подтверждает удаление/отзыв.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-025 / M5.02.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 25](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.47: Source/dependency failures

**ID:** `6-047` · **Legacy:** `M5.08.r06` · **Parent:** `M5.08` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Source/dependency failures,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.08.r01–05.
**When** выполнен ограниченный результат `M5.08.r06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Отказ одного источника не оставляет частично зарегистрированный plugin.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-008 / M5.08.r01, 6-009 / M5.08.r02, 6-010 / M5.08.r03, 6-026 / M5.08.r04, 6-027 / M5.08.r05.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 55](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.48: MCP refresh success/failure

**ID:** `6-048` · **Legacy:** `M5.16.r02` · **Parent:** `M5.16` · **FR:** FR24 · **Статус:** `planned`.

As a пользователь OpenCode,
I want MCP refresh success/failure,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.16.r01.
**When** выполнен ограниченный результат `M5.16.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Обе ветки имеют reference outcome.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-034 / M5.16.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 84](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.49: MCP logout/persistence

**ID:** `6-049` · **Legacy:** `M5.16.r03` · **Parent:** `M5.16` · **FR:** FR24 · **Статус:** `planned`.

As a пользователь OpenCode,
I want MCP logout/persistence,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.16.r01.
**When** выполнен ограниченный результат `M5.16.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Logout удаляет credential после restart.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-034 / M5.16.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 85](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.50: MCP reconnect

**ID:** `6-050` · **Legacy:** `M5.16.r04` · **Parent:** `M5.16` · **FR:** FR24 · **Статус:** `planned`.

As a пользователь OpenCode,
I want MCP reconnect,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.15, M5.16.r01.
**When** выполнен ограниченный результат `M5.16.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconnect после потери соединения без дублированной регистрации.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-016 / M5.15.r000, 6-034 / M5.16.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 86](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.51: MCP refused auth

**ID:** `6-051` · **Legacy:** `M5.16.r05` · **Parent:** `M5.16` · **FR:** FR24 · **Статус:** `planned`.

As a пользователь OpenCode,
I want MCP refused auth,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.16.r01, M4.
**When** выполнен ограниченный результат `M5.16.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Controlled refusal redacted, state preserved.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-034 / M5.16.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 87](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.52: Invocation

**ID:** `6-052` · **Legacy:** `M5.17.r04` · **Parent:** `M5.17` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Invocation,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.17.r02–03, M4.
**When** выполнен ограниченный результат `M5.17.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один command вызывает ожидаемый operation/result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-035 / M5.17.r02, 6-036 / M5.17.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 91](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.53: VCS plugin callback

**ID:** `6-053` · **Legacy:** `M5.18.r03` · **Parent:** `M5.18` · **FR:** FR25 · **Статус:** `planned`.

As a пользователь OpenCode,
I want VCS plugin callback,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.18.r01–02.
**When** выполнен ограниченный результат `M5.18.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Callback получает правильный repo/ref/diff.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-018 / M5.18.r01, 6-038 / M5.18.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 95](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.54: Goal complete

**ID:** `6-054` · **Legacy:** `M5.21.r03` · **Parent:** `M5.21` · **FR:** FR20 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Goal complete,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.21.r01–02.
**When** выполнен ограниченный результат `M5.21.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Complete state/output совпадают.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-023 / M5.21.r01, 6-042 / M5.21.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 107](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.55: Goal blocked/error

**ID:** `6-055` · **Legacy:** `M5.21.r04` · **Parent:** `M5.21` · **FR:** FR20 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Goal blocked/error,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.21.r01–02.
**When** выполнен ограниченный результат `M5.21.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Blocked/error состояние фиксируется корректно.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-023 / M5.21.r01, 6-042 / M5.21.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 108](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.56: Ошибка неизвестной модели/provider

**ID:** `6-056` · **Legacy:** `M5.01.r04` · **Parent:** `M5.01` · **FR:** FR9 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Ошибка неизвестной модели/provider,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.01.r01–03.
**When** выполнен ограниченный результат `M5.01.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Тот же public error/status, побочные изменения отсутствуют.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-001 / M5.01.r01, 6-024 / M5.01.r02, 6-043 / M5.01.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 20](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.57: Plugin source/open

**ID:** `6-057` · **Legacy:** `M5.11.r01` · **Parent:** `M5.11` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Plugin source/open,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.08.
**When** выполнен ограниченный результат `M5.11.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Открытие публикует те же регистрации.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-008 / M5.08.r01, 6-009 / M5.08.r02, 6-010 / M5.08.r03, 6-026 / M5.08.r04, 6-027 / M5.08.r05, 6-047 / M5.08.r06.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 62](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.58: Reload/replacement

**ID:** `6-058` · **Legacy:** `M5.11.r02` · **Parent:** `M5.11` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reload/replacement,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.11.r01.
**When** выполнен ограниченный результат `M5.11.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Новая версия активна, прежняя registration закрыта.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-057 / M5.11.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 63](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.59: Dispose

**ID:** `6-059` · **Legacy:** `M5.11.r03` · **Parent:** `M5.11` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Dispose,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.11.r01.
**When** выполнен ограниченный результат `M5.11.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Registrations/process/resources освобождены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-057 / M5.11.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 64](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.60: Failed registration rollback

**ID:** `6-060` · **Legacy:** `M5.11.r04` · **Parent:** `M5.11` · **FR:** FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Failed registration rollback,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.11.r01.
**When** выполнен ограниченный результат `M5.11.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Частичная регистрация отсутствует после отказа.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-057 / M5.11.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 65](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.61: Сверка всех V2 M5 IDs

**ID:** `6-061` · **Legacy:** `M5.22.r01` · **Parent:** `M5.22` · **FR:** FR6, FR7, FR9, FR10, FR11, FR20, FR24, FR25, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Сверка всех V2 M5 IDs,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.01–21.
**When** выполнен ограниченный результат `M5.22.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Для всех обязательных V2 ID есть акты по составу M5, включая весь API плагинов.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-001 / M5.01.r01, 6-024 / M5.01.r02, 6-043 / M5.01.r03, 6-056 / M5.01.r04, 6-002 / M5.02.r01, 6-025 / M5.02.r02, 6-044 / M5.02.r03, 6-045 / M5.02.r04, 6-046 / M5.02.r05, 6-003 / M5.03.r000, 6-004 / M5.04.r000, 6-005 / M5.05.r000, 6-006 / M5.06.r000, 6-007 / M5.07.r000, 6-008 / M5.08.r01, 6-009 / M5.08.r02, 6-010 / M5.08.r03, 6-026 / M5.08.r04, 6-027 / M5.08.r05, 6-047 / M5.08.r06, 6-011 / M5.09.r000, 6-012 / M5.10.r000, 6-057 / M5.11.r01, 6-058 / M5.11.r02, 6-059 / M5.11.r03, 6-060 / M5.11.r04, 6-013 / M5.12.r01, 6-028 / M5.12.r02, 6-029 / M5.12.r03, 6-030 / M5.12.r04, 6-014 / M5.13.r01, 6-031 / M5.13.r02, 6-032 / M5.13.r03, 6-033 / M5.13.r04, 6-015 / M5.14.r000, 6-016 / M5.15.r000, 6-034 / M5.16.r01, 6-048 / M5.16.r02, 6-049 / M5.16.r03, 6-050 / M5.16.r04, 6-051 / M5.16.r05, 6-017 / M5.17.r01, 6-035 / M5.17.r02, 6-036 / M5.17.r03, 6-052 / M5.17.r04, 6-037 / M5.17.r05, 6-018 / M5.18.r01, 6-038 / M5.18.r02, 6-053 / M5.18.r03, 6-039 / M5.18.r04, 6-040 / M5.18.r05, 6-019 / M5.19.r01, 6-020 / M5.19.r02, 6-021 / M5.19.r03, 6-041 / M5.19.r04, 6-022 / M5.20.r000, 6-023 / M5.21.r01, 6-042 / M5.21.r02, 6-054 / M5.21.r03, 6-055 / M5.21.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 109](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.62: Сверка legacy IDs и реально доступных plugins

**ID:** `6-062` · **Legacy:** `M5.22.r02` · **Parent:** `M5.22` · **FR:** FR6, FR7, FR9, FR10, FR11, FR20, FR24, FR25, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Сверка legacy IDs и реально доступных plugins,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.22.r01.
**When** выполнен ограниченный результат `M5.22.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Каждый unchanged fixture принят; отсутствующее обязательное evidence явно открыто.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-061 / M5.22.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 110](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Story 6.63: Итоговый M5 candidate review

**ID:** `6-063` · **Legacy:** `M5.22.r03` · **Parent:** `M5.22` · **FR:** FR6, FR7, FR9, FR10, FR11, FR20, FR24, FR25, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Итоговый M5 candidate review,
So that пользователь работает с Claude (Anthropic API и Claude Agent SDK), OpenAI-совместимыми API и OpenRouter, сохраняя весь API плагинов, MCP, команды и /goal.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.22.r01–02.
**When** выполнен ограниченный результат `M5.22.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один кандидат проходит проверки выбранных моделей, всего API плагинов и остальных обязательных функций M5.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 6-061 / M5.22.r01, 6-062 / M5.22.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 111](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/bridge-host/main.ts`, `rust/bridge-host/sdk.ts`, `rust/bridge-host/legacy.ts`.

### Шаблоны семейств — не исполняемые истории

| Legacy pattern | Результат после уточнения inventory | Источник |
| --- | --- | --- |
| `M5.03.r.<protocol-id>.text` | Text request/stream для указанного протокола | `specs/rust-atomic-plan-m5-m8.md:27` |
| `M5.03.r.<protocol-id>.tools` | Tool call/results для указанного протокола | `specs/rust-atomic-plan-m5-m8.md:28` |
| `M5.03.r.<protocol-id>.usage-cache` | Usage/cache поля | `specs/rust-atomic-plan-m5-m8.md:29` |
| `M5.03.r.<protocol-id>.reasoning-continuation` | Reasoning и continuation | `specs/rust-atomic-plan-m5-m8.md:30` |
| `M5.03.r.<protocol-id>.errors` | Ошибки/interrupt | `specs/rust-atomic-plan-m5-m8.md:31` |
| `M5.04.r.<sdk-id>.models` | Один SDK provider: model listing/selection | `specs/rust-atomic-plan-m5-m8.md:33` |
| `M5.04.r.<sdk-id>.stream` | Один SDK provider: stream frames | `specs/rust-atomic-plan-m5-m8.md:34` |
| `M5.04.r.<sdk-id>.abort` | Один SDK provider: abort | `specs/rust-atomic-plan-m5-m8.md:35` |
| `M5.04.r.<sdk-id>.resources` | Один SDK provider: resource lifecycle | `specs/rust-atomic-plan-m5-m8.md:36` |
| `M5.04.r.<sdk-id>.errors` | Один SDK provider: errors | `specs/rust-atomic-plan-m5-m8.md:37` |
| `M5.05.r.<route-id>.body-result` | Inline request/response одного route | `specs/rust-atomic-plan-m5-m8.md:39` |
| `M5.05.r.<route-id>.errors` | Inline ошибки одного route | `specs/rust-atomic-plan-m5-m8.md:40` |
| `M5.06.r.<route-id>.frames` | Framing/decoder одного route | `specs/rust-atomic-plan-m5-m8.md:42` |
| `M5.06.r.<route-id>.termination` | Natural end и truncation | `specs/rust-atomic-plan-m5-m8.md:43` |
| `M5.06.r.<route-id>.cancel` | Cancel одного stream route | `specs/rust-atomic-plan-m5-m8.md:44` |
| `M5.06.r.<route-id>.errors` | Stream errors одного route | `specs/rust-atomic-plan-m5-m8.md:45` |
| `M5.07.r.<route-id>.submit` | Submit одного route | `specs/rust-atomic-plan-m5-m8.md:47` |
| `M5.07.r.<route-id>.poll-resume` | Poll/resume одного route | `specs/rust-atomic-plan-m5-m8.md:48` |
| `M5.07.r.<route-id>.cancel-error` | Cancel/error одного route | `specs/rust-atomic-plan-m5-m8.md:49` |
| `M5.09.r.<domain>.<method>.transform-order` | Одно Promise method с hooks/transforms | `specs/rust-atomic-plan-m5-m8.md:57` |
| `M5.09.r.<domain>.<method>.error` | Ошибка одного Promise method | `specs/rust-atomic-plan-m5-m8.md:58` |
| `M5.10.r.<domain>.<method>.scope` | Один Effect method normal scope | `specs/rust-atomic-plan-m5-m8.md:60` |
| `M5.10.r.<domain>.<method>.finalizer` | Один Effect method interrupted/error scope | `specs/rust-atomic-plan-m5-m8.md:61` |
| `M5.14.r.<fixture-id>.entrypoint` | Один fixture: legacy entrypoint | `specs/rust-atomic-plan-m5-m8.md:75` |
| `M5.14.r.<fixture-id>.hooks-options` | Один fixture: hooks/options callbacks | `specs/rust-atomic-plan-m5-m8.md:76` |
| `M5.14.r.<fixture-id>.tools-bunshell` | Один fixture: tools/BunShell | `specs/rust-atomic-plan-m5-m8.md:77` |
| `M5.14.r.<fixture-id>.auth-sdk` | Один fixture: auth и SDK callbacks | `specs/rust-atomic-plan-m5-m8.md:78` |
| `M5.15.r.<transport-id>.connect-list` | Один transport connect/list | `specs/rust-atomic-plan-m5-m8.md:80` |
| `M5.15.r.<transport-id>.call` | Один transport tool call | `specs/rust-atomic-plan-m5-m8.md:81` |
| `M5.15.r.<transport-id>.cancel-disconnect` | Один transport cancellation/disconnect | `specs/rust-atomic-plan-m5-m8.md:82` |
| `M5.20.r.<operation-id>.success` | Один extension operation | `specs/rust-atomic-plan-m5-m8.md:103` |
| `M5.20.r.<operation-id>.failure-policy` | Ошибка/policy одного operation | `specs/rust-atomic-plan-m5-m8.md:104` |

## Epic 7: Привычные интерфейсы и интеграции работают с Rust

Пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Legacy phase:** `M6`. **Историй:** 63. **FR:** FR1, FR6, FR8, FR14, FR15, FR16, FR17, FR20, FR23. Все NFR обязательны в относящемся scope.

### Story 7.1: Inventory HTTP routes × method × success/error/default/OpenAPI cases M0.38

**ID:** `7-001` · **Legacy:** `M6.01.r000` · **Parent:** `M6.01` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Inventory HTTP routes × method × success/error/default/OpenAPI cases M0.38,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.
**When** выполнен ограниченный результат `M6.01.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Каждая route/method/outcome имеет stable key.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.38.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 119](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.2: Inventory auth × CORS × Location route matrix

**ID:** `7-002` · **Legacy:** `M6.02.r000` · **Parent:** `M6.02` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Inventory auth × CORS × Location route matrix,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.38.
**When** выполнен ограниченный результат `M6.02.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Конечные allowed/denied/preflight/location combinations перечислены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.38.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 121](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.3: SSE cursor/order

**ID:** `7-003` · **Legacy:** `M6.03.r01` · **Parent:** `M6.03` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want SSE cursor/order,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.39.
**When** выполнен ограниченный результат `M6.03.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Replay и live последовательность соответствует M0.39.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.39.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 123](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.4: SSE framing

**ID:** `7-004` · **Legacy:** `M6.03.r02` · **Parent:** `M6.03` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want SSE framing,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.39.
**When** выполнен ограниченный результат `M6.03.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Каждый frame кодируется/декодируется в ожидаемый event.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.39.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 124](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.5: WS handshake/correlation

**ID:** `7-005` · **Legacy:** `M6.04.r01` · **Parent:** `M6.04` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want WS handshake/correlation,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.40.
**When** выполнен ограниченный результат `M6.04.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing client maps response to request.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.40.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 128](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.6: Reconnect/errors

**ID:** `7-006` · **Legacy:** `M6.04.r04` · **Parent:** `M6.04` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reconnect/errors,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.40.
**When** выполнен ограниченный результат `M6.04.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconnect/error outcomes match baseline.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.40.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 131](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.7: Form render/schema

**ID:** `7-007` · **Legacy:** `M6.05.r01` · **Parent:** `M6.05` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Form render/schema,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.41, M4.07.
**When** выполнен ограниченный результат `M6.05.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing form consumer sees same schema.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.41, M4.07.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 132](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.8: PTY create/read/write

**ID:** `7-008` · **Legacy:** `M6.06.r01` · **Parent:** `M6.06` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want PTY create/read/write,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.42.
**When** выполнен ограниченный результат `M6.06.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Bytes and ordering match M0.42.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.42.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 135](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.9: Attach/detach

**ID:** `7-009` · **Legacy:** `M6.07.r01` · **Parent:** `M6.07` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Attach/detach,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.42.
**When** выполнен ограниченный результат `M6.07.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Session reconnects to same terminal.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.42.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 139](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.10: LSP startup/shutdown

**ID:** `7-010` · **Legacy:** `M6.08.r01` · **Parent:** `M6.08` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want LSP startup/shutdown,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Public LSP interface.
**When** выполнен ограниченный результат `M6.08.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Server lifecycle and owned children verified.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 143](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.11: Watch subscription/change

**ID:** `7-011` · **Legacy:** `M6.09.r01` · **Parent:** `M6.09` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Watch subscription/change,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Public watcher API.
**When** выполнен ограниченный результат `M6.09.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Create/change events match.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 147](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.12: ACP handshake

**ID:** `7-012` · **Legacy:** `M6.10.r01` · **Parent:** `M6.10` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want ACP handshake,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.16.
**When** выполнен ограниченный результат `M6.10.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing client negotiates same capabilities.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.16.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 150](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.13: Election/discovery

**ID:** `7-013` · **Legacy:** `M6.11.r01` · **Parent:** `M6.11` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Election/discovery,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Service reference.
**When** выполнен ограниченный результат `M6.11.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One elected service and correct endpoint.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 153](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.14: JSON successful completion

**ID:** `7-014` · **Legacy:** `M6.12.r.RUN09.success` · **Parent:** `M6.12` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want JSON successful completion,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Existing RUN09 contract.
**When** выполнен ограниченный результат `M6.12.r.RUN09.success` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each successful JSON branch emits required step_start/text/step_finish.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 158](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.15: JSON provider failure

**ID:** `7-015` · **Legacy:** `M6.12.r.RUN09.provider-error` · **Parent:** `M6.12` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want JSON provider failure,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: RUN09.
**When** выполнен ограниченный результат `M6.12.r.RUN09.provider-error` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** step_start/error; source defect not copied.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 159](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.16: Configured standalone model catalog

**ID:** `7-016` · **Legacy:** `M6.12.r.MODELS06` · **Parent:** `M6.12` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Configured standalone model catalog,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: MODELS06.
**When** выполнен ограниченный результат `M6.12.r.MODELS06` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Full sorted catalog after init without private endpoint discovery.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 160](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.17: Solid app start/session

**ID:** `7-017` · **Legacy:** `M6.13.r01` · **Parent:** `M6.13` · **FR:** FR1 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Solid app start/session,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.43.
**When** выполнен ограниченный результат `M6.13.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing web app uses Rust server and sees same session.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.43.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 161](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.18: Production TUI start/session

**ID:** `7-018` · **Legacy:** `M6.14.r01` · **Parent:** `M6.14` · **FR:** FR1, FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Production TUI start/session,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.03, M3.
**When** выполнен ограниченный результат `M6.14.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing TUI connects to Rust service.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.03.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 165](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.19: Electron startup/server lifecycle

**ID:** `7-019` · **Legacy:** `M6.15.r01` · **Parent:** `M6.15` · **FR:** FR1 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Electron startup/server lifecycle,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Existing app baseline.
**When** выполнен ограниченный результат `M6.15.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing desktop starts/stops correct server.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 169](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.20: Client package dependency graph

**ID:** `7-020` · **Legacy:** `M6.16.r.DEPENDENCY-BOUNDARY` · **Parent:** `M6.16` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Client package dependency graph,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Dependency rule.
**When** выполнен ограниченный результат `M6.16.r.DEPENDENCY-BOUNDARY` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** No runtime edge from Client to Core/Server.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 174](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.21: Embedded router

**ID:** `7-021` · **Legacy:** `M6.17.r01` · **Parent:** `M6.17` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Embedded router,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M1 bridge.
**When** выполнен ограниченный результат `M6.17.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing host invokes same routes in process.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 175](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.22: Plugin registration

**ID:** `7-022` · **Legacy:** `M6.17.r03` · **Parent:** `M6.17` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Plugin registration,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5.
**When** выполнен ограниченный результат `M6.17.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Host registers/disposes same plugin interface.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 177](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.23: Telegram notification success

**ID:** `7-023` · **Legacy:** `M6.20.r01` · **Parent:** `M6.20` · **FR:** FR20 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Telegram notification success,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.60, M4 policy.
**When** выполнен ограниченный результат `M6.20.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Message/content/destination match M0.60.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.60.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 185](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.24: Inventory remaining consumer integration calls

**ID:** `7-024` · **Legacy:** `M6.21.r000` · **Parent:** `M6.21` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Inventory remaining consumer integration calls,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.43+ source inventory.
**When** выполнен ограниченный результат `M6.21.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stable consumer/call IDs from simulation/plugin-browser/util/theme/codemode/console/billing/stats/sites/infra; exclude product rewrites.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.43.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 188](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.25: Reconnect

**ID:** `7-025` · **Legacy:** `M6.03.r03` · **Parent:** `M6.03` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reconnect,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.03.r01–02.
**When** выполнен ограниченный результат `M6.03.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Reconnect продолжает правильный cursor.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-003 / M6.03.r01, 7-004 / M6.03.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 125](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.26: Backpressure

**ID:** `7-026` · **Legacy:** `M6.03.r04` · **Parent:** `M6.03` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Backpressure,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.03.r02.
**When** выполнен ограниченный результат `M6.03.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Медленный reader не теряет/переупорядочивает события.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-004 / M6.03.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 126](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.27: Pending request disconnect

**ID:** `7-027` · **Legacy:** `M6.04.r02` · **Parent:** `M6.04` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Pending request disconnect,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.04.r01.
**When** выполнен ограниченный результат `M6.04.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Pending callers receive expected error.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-005 / M6.04.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 129](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.28: WS cancel

**ID:** `7-028` · **Legacy:** `M6.04.r03` · **Parent:** `M6.04` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want WS cancel,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.04.r01.
**When** выполнен ограниченный результат `M6.04.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancel stops operation, connection remains valid when expected.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-005 / M6.04.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 130](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.29: Submit/validation

**ID:** `7-029` · **Legacy:** `M6.05.r02` · **Parent:** `M6.05` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Submit/validation,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.05.r01.
**When** выполнен ограниченный результат `M6.05.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Valid/invalid submissions match.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-007 / M6.05.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 133](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.30: Cancel/permissions

**ID:** `7-030` · **Legacy:** `M6.05.r03` · **Parent:** `M6.05` · **FR:** FR14 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cancel/permissions,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.05.r01, M4.
**When** выполнен ограниченный результат `M6.05.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancel and denied submit match M4 policy.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-007 / M6.05.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 134](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.31: Resize

**ID:** `7-031` · **Legacy:** `M6.06.r02` · **Parent:** `M6.06` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Resize,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.06.r01.
**When** выполнен ограниченный результат `M6.06.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Terminal size event visible.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-008 / M6.06.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 136](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.32: Exit/signal

**ID:** `7-032` · **Legacy:** `M6.06.r03` · **Parent:** `M6.06` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Exit/signal,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.06.r01.
**When** выполнен ограниченный результат `M6.06.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Exit status/signal delivered exactly once.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-008 / M6.06.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 137](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.33: Cleanup/error

**ID:** `7-033` · **Legacy:** `M6.06.r04` · **Parent:** `M6.06` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cleanup/error,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.06.r01, M4.
**When** выполнен ограниченный результат `M6.06.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Owned process/PTY ends on failure.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-008 / M6.06.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 138](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.34: Reconnect

**ID:** `7-034` · **Legacy:** `M6.07.r02` · **Parent:** `M6.07` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reconnect,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.07.r01.
**When** выполнен ограниченный результат `M6.07.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stream resumes with correct output boundary.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-009 / M6.07.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 140](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.35: Server restart

**ID:** `7-035` · **Legacy:** `M6.07.r03` · **Parent:** `M6.07` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Server restart,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.07.r01.
**When** выполнен ограниченный результат `M6.07.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Declared persistence/termination behavior matches baseline.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-009 / M6.07.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 141](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.36: Retention/exit

**ID:** `7-036` · **Legacy:** `M6.07.r04` · **Parent:** `M6.07` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Retention/exit,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.07.r01.
**When** выполнен ограниченный результат `M6.07.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Retention and terminal exit are exact.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-009 / M6.07.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 142](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.37: Diagnostics

**ID:** `7-037` · **Legacy:** `M6.08.r02` · **Parent:** `M6.08` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Diagnostics,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.08.r01.
**When** выполнен ограниченный результат `M6.08.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Known fixture produces same diagnostics/order.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-010 / M6.08.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 144](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.38: Request response

**ID:** `7-038` · **Legacy:** `M6.08.r03` · **Parent:** `M6.08` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Request response,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.08.r01.
**When** выполнен ограниченный результат `M6.08.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each pinned request returns same result.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-010 / M6.08.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 145](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.39: Cancel/errors

**ID:** `7-039` · **Legacy:** `M6.08.r04` · **Parent:** `M6.08` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cancel/errors,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.08.r01, M4.
**When** выполнен ограниченный результат `M6.08.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancellation and failure release resources.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-010 / M6.08.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 146](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.40: Delete/rename

**ID:** `7-040` · **Legacy:** `M6.09.r02` · **Parent:** `M6.09` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Delete/rename,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.09.r01.
**When** выполнен ограниченный результат `M6.09.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Exact event pair/order.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-011 / M6.09.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 148](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.41: Unsubscribe/cleanup

**ID:** `7-041` · **Legacy:** `M6.09.r03` · **Parent:** `M6.09` · **FR:** FR16 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Unsubscribe/cleanup,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.09.r01.
**When** выполнен ограниченный результат `M6.09.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** No events/resources after close.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-011 / M6.09.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 149](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.42: Session/prompt

**ID:** `7-042` · **Legacy:** `M6.10.r02` · **Parent:** `M6.10` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Session/prompt,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.10.r01.
**When** выполнен ограниченный результат `M6.10.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Session and prompt outcome match.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-012 / M6.10.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 151](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.43: Cancel/errors

**ID:** `7-043` · **Legacy:** `M6.10.r03` · **Parent:** `M6.10` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cancel/errors,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.10.r01.
**When** выполнен ограниченный результат `M6.10.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Cancellation/error surfaced, resources closed.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-012 / M6.10.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 152](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.44: Credentials/channel

**ID:** `7-044` · **Legacy:** `M6.11.r02` · **Parent:** `M6.11` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Credentials/channel,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.11.r01.
**When** выполнен ограниченный результат `M6.11.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Client authenticates on selected channel.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-013 / M6.11.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 154](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.45: Update/replacement

**ID:** `7-045` · **Legacy:** `M6.11.r03` · **Parent:** `M6.11` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Update/replacement,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.11.r01.
**When** выполнен ограниченный результат `M6.11.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Version replacement has same warning/preservation.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-013 / M6.11.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 155](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.46: Stop/failure

**ID:** `7-046` · **Legacy:** `M6.11.r04` · **Parent:** `M6.11` · **FR:** FR17 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Stop/failure,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.11.r01, M4.
**When** выполнен ограниченный результат `M6.11.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Service stops and owned generation exits.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-013 / M6.11.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 156](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.47: Web stream

**ID:** `7-047` · **Legacy:** `M6.13.r02` · **Parent:** `M6.13` · **FR:** FR1 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Web stream,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.13.r01.
**When** выполнен ограниченный результат `M6.13.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stream renders expected events.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-017 / M6.13.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 162](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.48: Web forms

**ID:** `7-048` · **Legacy:** `M6.13.r03` · **Parent:** `M6.13` · **FR:** FR1 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Web forms,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.13.r01, M4.07.
**When** выполнен ограниченный результат `M6.13.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Submit/validation behavior matches.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-017 / M6.13.r01.
**Остальные source gates:** M4.07.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 163](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.49: Render/actions

**ID:** `7-049` · **Legacy:** `M6.14.r02` · **Parent:** `M6.14` · **FR:** FR1, FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Render/actions,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.14.r01.
**When** выполнен ограниченный результат `M6.14.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Production component output/action matches.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-018 / M6.14.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 166](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.50: Reconnect/dispose

**ID:** `7-050` · **Legacy:** `M6.14.r03` · **Parent:** `M6.14` · **FR:** FR1, FR6 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reconnect/dispose,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.14.r01.
**When** выполнен ограниченный результат `M6.14.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** State and resources close correctly.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-018 / M6.14.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 167](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.51: Update integration

**ID:** `7-051` · **Legacy:** `M6.15.r03` · **Parent:** `M6.15` · **FR:** FR1 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Update integration,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.15.r01, M8.05.
**When** выполнен ограниченный результат `M6.15.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Update completion/failure preserves working app.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-019 / M6.15.r01.
**Остальные source gates:** M8.05.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 171](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.52: Embedded callbacks

**ID:** `7-052` · **Legacy:** `M6.17.r02` · **Parent:** `M6.17` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Embedded callbacks,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.17.r01.
**When** выполнен ограниченный результат `M6.17.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Callback/reentry/error return correctly.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-021 / M6.17.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 176](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.53: Native bridge

**ID:** `7-053` · **Legacy:** `M6.17.r05` · **Parent:** `M6.17` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Native bridge,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.17.r01.
**When** выполнен ограниченный результат `M6.17.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Selected bridge passes same-process integration without HTTP detour.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-021 / M6.17.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 179](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.54: Workerd artifact

**ID:** `7-054` · **Legacy:** `M6.18.r01` · **Parent:** `M6.18` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Workerd artifact,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36, M6.16.
**When** выполнен ограниченный результат `M6.18.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Prepared artifact builds for Workerd.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-020 / M6.16.r.DEPENDENCY-BOUNDARY.
**Остальные source gates:** M0.36.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 180](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.55: Telegram send failure

**ID:** `7-055` · **Legacy:** `M6.20.r02` · **Parent:** `M6.20` · **FR:** FR20 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Telegram send failure,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.20.r01.
**When** выполнен ограниченный результат `M6.20.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Retry/error behavior matches and is bounded.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-023 / M6.20.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 186](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.56: Cancel/disconnect

**ID:** `7-056` · **Legacy:** `M6.03.r05` · **Parent:** `M6.03` · **FR:** FR15 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Cancel/disconnect,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.03.r03–04.
**When** выполнен ограниченный результат `M6.03.r05` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Ресурс закрывается, retry не скрывает отказ.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-025 / M6.03.r03, 7-026 / M6.03.r04.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 127](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.57: Web terminal

**ID:** `7-057` · **Legacy:** `M6.13.r04` · **Parent:** `M6.13` · **FR:** FR1 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Web terminal,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.13.r01, M6.06.
**When** выполнен ограниченный результат `M6.13.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Terminal input/output/exit matches.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-008 / M6.06.r01, 7-031 / M6.06.r02, 7-032 / M6.06.r03, 7-033 / M6.06.r04, 7-017 / M6.13.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 164](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.58: Session/terminal

**ID:** `7-058` · **Legacy:** `M6.15.r02` · **Parent:** `M6.15` · **FR:** FR1 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Session/terminal,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.15.r01, M6.06.
**When** выполнен ограниченный результат `M6.15.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Desktop session and terminal behave as baseline.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-008 / M6.06.r01, 7-031 / M6.06.r02, 7-032 / M6.06.r03, 7-033 / M6.06.r04, 7-019 / M6.15.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 170](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.59: asyncDispose

**ID:** `7-059` · **Legacy:** `M6.17.r04` · **Parent:** `M6.17` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want asyncDispose,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.17.r01–03.
**When** выполнен ограниченный результат `M6.17.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Shutdown awaits all owned tasks/resources.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-021 / M6.17.r01, 7-052 / M6.17.r02, 7-022 / M6.17.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 178](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.60: Runtime unsupported API failures

**ID:** `7-060` · **Legacy:** `M6.18.r.API-BOUNDARY` · **Parent:** `M6.18` · **FR:** FR8 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Runtime unsupported API failures,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.18.r01.
**When** выполнен ограниченный результат `M6.18.r.API-BOUNDARY` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Unsupported runtime behavior is explicit and bounded.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-054 / M6.18.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 182](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.61: V2/legacy route coverage

**ID:** `7-061` · **Legacy:** `M6.22.r01` · **Parent:** `M6.22` · **FR:** FR1, FR8, FR14, FR15, FR16, FR17, FR20, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want V2/legacy route coverage,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.01–12,19–21.
**When** выполнен ограниченный результат `M6.22.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Every required method/outcome leaf closed.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-001 / M6.01.r000, 7-002 / M6.02.r000, 7-003 / M6.03.r01, 7-004 / M6.03.r02, 7-025 / M6.03.r03, 7-026 / M6.03.r04, 7-056 / M6.03.r05, 7-005 / M6.04.r01, 7-027 / M6.04.r02, 7-028 / M6.04.r03, 7-006 / M6.04.r04, 7-007 / M6.05.r01, 7-029 / M6.05.r02, 7-030 / M6.05.r03, 7-008 / M6.06.r01, 7-031 / M6.06.r02, 7-032 / M6.06.r03, 7-033 / M6.06.r04, 7-009 / M6.07.r01, 7-034 / M6.07.r02, 7-035 / M6.07.r03, 7-036 / M6.07.r04, 7-010 / M6.08.r01, 7-037 / M6.08.r02, 7-038 / M6.08.r03, 7-039 / M6.08.r04, 7-011 / M6.09.r01, 7-040 / M6.09.r02, 7-041 / M6.09.r03, 7-012 / M6.10.r01, 7-042 / M6.10.r02, 7-043 / M6.10.r03, 7-013 / M6.11.r01, 7-044 / M6.11.r02, 7-045 / M6.11.r03, 7-046 / M6.11.r04, 7-016 / M6.12.r.MODELS06, 7-015 / M6.12.r.RUN09.provider-error, 7-014 / M6.12.r.RUN09.success.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 190](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.62: Consumer/SDK coverage

**ID:** `7-062` · **Legacy:** `M6.22.r02` · **Parent:** `M6.22` · **FR:** FR1, FR8, FR14, FR15, FR16, FR17, FR20, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Consumer/SDK coverage,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.13–18,21.
**When** выполнен ограниченный результат `M6.22.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Every consumer method leaf closed.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-017 / M6.13.r01, 7-047 / M6.13.r02, 7-048 / M6.13.r03, 7-057 / M6.13.r04, 7-018 / M6.14.r01, 7-049 / M6.14.r02, 7-050 / M6.14.r03, 7-019 / M6.15.r01, 7-058 / M6.15.r02, 7-051 / M6.15.r03, 7-020 / M6.16.r.DEPENDENCY-BOUNDARY, 7-021 / M6.17.r01, 7-052 / M6.17.r02, 7-022 / M6.17.r03, 7-059 / M6.17.r04, 7-053 / M6.17.r05, 7-060 / M6.18.r.API-BOUNDARY, 7-054 / M6.18.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 191](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Story 7.63: Integrated candidate review

**ID:** `7-063` · **Legacy:** `M6.22.r03` · **Parent:** `M6.22` · **FR:** FR1, FR8, FR14, FR15, FR16, FR17, FR20, FR23 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Integrated candidate review,
So that пользователь сохраняет UI, clients/SDK, терминалы, CLI/service/ACP и уведомления без скрытого TS backend.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.22.r01–02.
**When** выполнен ограниченный результат `M6.22.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** One candidate passes required corpus and review.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 7-061 / M6.22.r01, 7-062 / M6.22.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 192](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/serve.rs`, `rust/target/continuation-worktree/rust/cli/src/tui_api.rs`, `packages/protocol/`, `packages/client/`.

### Шаблоны семейств — не исполняемые истории

| Legacy pattern | Результат после уточнения inventory | Источник |
| --- | --- | --- |
| `M6.01.r.<route>.<method>.<outcome>` | Один HTTP tuple | `specs/rust-atomic-plan-m5-m8.md:120` |
| `M6.02.r.<case-id>` | Один access/routing outcome | `specs/rust-atomic-plan-m5-m8.md:122` |
| `M6.12.r.<inventory-id>` | One remaining CLI command/flag/env/default tuple from M0.02–30 | `specs/rust-atomic-plan-m5-m8.md:157` |
| `M6.14.r.<plugin-id>` | One unchanged TUI plugin | `specs/rust-atomic-plan-m5-m8.md:168` |
| `M6.16.r.<method-id>.promise` | One Promise client SDK method | `specs/rust-atomic-plan-m5-m8.md:172` |
| `M6.16.r.<method-id>.effect` | One Effect client SDK method | `specs/rust-atomic-plan-m5-m8.md:173` |
| `M6.18.r.<entrypoint-id>` | One existing Workerd entrypoint | `specs/rust-atomic-plan-m5-m8.md:181` |
| `M6.19.r.<legacy-call-id>.success` | One legacy client call | `specs/rust-atomic-plan-m5-m8.md:183` |
| `M6.19.r.<legacy-call-id>.error` | One legacy client failure | `specs/rust-atomic-plan-m5-m8.md:184` |
| `M6.20.r.<destination-id>` | One destination proxy route | `specs/rust-atomic-plan-m5-m8.md:187` |
| `M6.21.r.<consumer-id>.<call-id>` | One consumer API call | `specs/rust-atomic-plan-m5-m8.md:189` |

## Epic 8: Данные переносятся и возвращаются без потерь

Пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Legacy phase:** `M7`. **Историй:** 41. **FR:** FR18, FR19. Все NFR обязательны в относящемся scope.

### Story 8.1: Source schema inventory

**ID:** `8-001` · **Legacy:** `M7.01.r01` · **Parent:** `M7.01` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Source schema inventory,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.49.
**When** выполнен ограниченный результат `M7.01.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все поддерживаемые версии M0.49 имеют immutable ID и fixture.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.49.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 200](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.2: Version router/manifest

**ID:** `8-002` · **Legacy:** `M7.01.r02` · **Parent:** `M7.01` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Version router/manifest,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: Все mappings.
**When** выполнен ограниченный результат `M7.01.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Один и тот же input выдаёт byte-stable migration manifest.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 202](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.3: Stop old writer

**ID:** `8-003` · **Legacy:** `M7.02.r01` · **Parent:** `M7.02` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Stop old writer,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.01.
**When** выполнен ограниченный результат `M7.02.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Активных писателей нет до backup.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-001 / M7.01.r01, 8-002 / M7.01.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 203](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.4: WAL-consistent backup

**ID:** `8-004` · **Legacy:** `M7.02.r02` · **Parent:** `M7.02` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want WAL-consistent backup,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.02.r01.
**When** выполнен ограниченный результат `M7.02.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Backup проходит integrity check, оригинал hash-неизменен.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-003 / M7.02.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 204](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.5: Restore backup copy

**ID:** `8-005` · **Legacy:** `M7.02.r03` · **Parent:** `M7.02` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Restore backup copy,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.02.r02.
**When** выполнен ограниченный результат `M7.02.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Копия восстанавливается без изменения исходника.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-004 / M7.02.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 205](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.6: Compatible dry-run

**ID:** `8-006` · **Legacy:** `M7.03.r01` · **Parent:** `M7.03` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Compatible dry-run,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.02.
**When** выполнен ограниченный результат `M7.03.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Показывает counts/changes без записи в источник.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-003 / M7.02.r01, 8-004 / M7.02.r02, 8-005 / M7.02.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 206](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.7: Unknown schema rejection

**ID:** `8-007` · **Legacy:** `M7.03.r02` · **Parent:** `M7.03` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Unknown schema rejection,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03.r01.
**When** выполнен ограниченный результат `M7.03.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Нет изменений, ошибка называет версию.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 207](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.8: Corrupt DB rejection

**ID:** `8-008` · **Legacy:** `M7.03.r03` · **Parent:** `M7.03` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Corrupt DB rejection,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03.r01.
**When** выполнен ограниченный результат `M7.03.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Нет изменений, bounded diagnostic.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 208](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.9: Sessions/IDs/relations

**ID:** `8-009` · **Legacy:** `M7.04.r.session` · **Parent:** `M7.04` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Sessions/IDs/relations,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03.
**When** выполнен ограниченный результат `M7.04.r.session` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** ID и связи сверены против manifest.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 209](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.10: Messages/order

**ID:** `8-010` · **Legacy:** `M7.04.r.messages` · **Parent:** `M7.04` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Messages/order,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03.
**When** выполнен ограниченный результат `M7.04.r.messages` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все сообщения и их порядок совпали.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 210](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.11: Events/order

**ID:** `8-011` · **Legacy:** `M7.04.r.events` · **Parent:** `M7.04` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Events/order,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03.
**When** выполнен ограниченный результат `M7.04.r.events` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все durable события и порядок совпали.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 211](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.12: Instruction blobs

**ID:** `8-012` · **Legacy:** `M7.05.r.blobs` · **Parent:** `M7.05` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Instruction blobs,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03.
**When** выполнен ограниченный результат `M7.05.r.blobs` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Bytes/hash совпадают.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 213](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.13: Plugin durable storage

**ID:** `8-013` · **Legacy:** `M7.06.r.storage` · **Parent:** `M7.06` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Plugin durable storage,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03, M5.12.
**When** выполнен ограниченный результат `M7.06.r.storage` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Values/revisions сохраняются.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** M5.12.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 216](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.14: Plugin options

**ID:** `8-014` · **Legacy:** `M7.06.r.options` · **Parent:** `M7.06` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Plugin options,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03.
**When** выполнен ограниченный результат `M7.06.r.options` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Config values и defaults совпадают.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 217](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.15: Pending inbox items

**ID:** `8-015` · **Legacy:** `M7.07.r.pending` · **Parent:** `M7.07` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Pending inbox items,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03, M3.
**When** выполнен ограниченный результат `M7.07.r.pending` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** ID/type/payload/delivery mode сохраняются.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 219](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.16: Recovery claims

**ID:** `8-016` · **Legacy:** `M7.08.r.claims` · **Parent:** `M7.08` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Recovery claims,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.03, M3.
**When** выполнен ограниченный результат `M7.08.r.claims` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Busy/recovery ownership flags корректны.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 222](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.17: Confirmed projection state

**ID:** `8-017` · **Legacy:** `M7.04.r.projections` · **Parent:** `M7.04` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Confirmed projection state,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.04.r.session/messages/events.
**When** выполнен ограниченный результат `M7.04.r.projections` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Folded state совпал с source readback.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-009 / M7.04.r.session.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 212](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.18: Instruction state/entries/epochs

**ID:** `8-018` · **Legacy:** `M7.05.r.state` · **Parent:** `M7.05` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Instruction state/entries/epochs,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.05.r.blobs.
**When** выполнен ограниченный результат `M7.05.r.state` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Keys, values, chronology совпадают.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-012 / M7.05.r.blobs.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 214](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.19: Instance relations

**ID:** `8-019` · **Legacy:** `M7.06.r.instances` · **Parent:** `M7.06` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Instance relations,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.06.r.storage/options.
**When** выполнен ограниченный результат `M7.06.r.instances` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все instance references разрешаются.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-013 / M7.06.r.storage.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 218](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.20: Conflict/idempotency

**ID:** `8-020` · **Legacy:** `M7.07.r.conflicts` · **Parent:** `M7.07` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Conflict/idempotency,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.07.r.pending.
**When** выполнен ограниченный результат `M7.07.r.conflicts` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Повторные IDs дают прежнюю first-admission семантику.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-015 / M7.07.r.pending.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 220](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.21: Pending controls

**ID:** `8-021` · **Legacy:** `M7.07.r.controls` · **Parent:** `M7.07` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Pending controls,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.07.r.pending.
**When** выполнен ограниченный результат `M7.07.r.controls` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Control order/state совпадают.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-015 / M7.07.r.pending.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 221](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.22: Attempt counts/budgets

**ID:** `8-022` · **Legacy:** `M7.08.r.attempts` · **Parent:** `M7.08` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Attempt counts/budgets,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.08.r.claims.
**When** выполнен ограниченный результат `M7.08.r.attempts` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Retry accounting не увеличивает allowance ошибочно.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-016 / M7.08.r.claims.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 223](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.23: Durable jobs/restart

**ID:** `8-023` · **Legacy:** `M7.08.r.jobs` · **Parent:** `M7.08` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Durable jobs/restart,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.08.r.claims/attempts.
**When** выполнен ограниченный результат `M7.08.r.jobs` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Jobs resume согласно at-least-once contract.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-016 / M7.08.r.claims.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 224](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.24: Instruction history rendering

**ID:** `8-024` · **Legacy:** `M7.05.r.render` · **Parent:** `M7.05` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Instruction history rendering,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.05.r.state.
**When** выполнен ограниченный результат `M7.05.r.render` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Public render совпадает на fixture.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-018 / M7.05.r.state.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 215](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.25: Backup→dry-run→import

**ID:** `8-025` · **Legacy:** `M7.12.r.backup-import` · **Parent:** `M7.12` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Backup→dry-run→import,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.02–04.
**When** выполнен ограниченный результат `M7.12.r.backup-import` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Rehearsal проходит на versioned copy.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-003 / M7.02.r01, 8-004 / M7.02.r02, 8-005 / M7.02.r03, 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03, 8-011 / M7.04.r.events, 8-010 / M7.04.r.messages, 8-017 / M7.04.r.projections, 8-009 / M7.04.r.session.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 234](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.26: TS/Rust read-only copies

**ID:** `8-026` · **Legacy:** `M7.09.r.public-read` · **Parent:** `M7.09` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want TS/Rust read-only copies,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.04–08.
**When** выполнен ограниченный результат `M7.09.r.public-read` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Эквивалентные запросы не меняют данные.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-011 / M7.04.r.events, 8-010 / M7.04.r.messages, 8-017 / M7.04.r.projections, 8-009 / M7.04.r.session, 8-012 / M7.05.r.blobs, 8-024 / M7.05.r.render, 8-018 / M7.05.r.state, 8-019 / M7.06.r.instances, 8-014 / M7.06.r.options, 8-013 / M7.06.r.storage, 8-020 / M7.07.r.conflicts, 8-021 / M7.07.r.controls, 8-015 / M7.07.r.pending, 8-022 / M7.08.r.attempts, 8-016 / M7.08.r.claims, 8-023 / M7.08.r.jobs.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 225](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.27: New writes after import

**ID:** `8-027` · **Legacy:** `M7.12.r.rust-write` · **Parent:** `M7.12` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want New writes after import,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.12.r.backup-import.
**When** выполнен ограниченный результат `M7.12.r.rust-write` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Записи фиксируются в отдельной Rust-owned copy.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-025 / M7.12.r.backup-import.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 235](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.28: Dataset-wide verification

**ID:** `8-028` · **Legacy:** `M7.09.r.manifest` · **Parent:** `M7.09` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Dataset-wide verification,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.09.r.public-read.
**When** выполнен ограниченный результат `M7.09.r.manifest` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все counts, keys, links и hashes из manifest сверены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-026 / M7.09.r.public-read.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 226](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.29: Validation failure report

**ID:** `8-029` · **Legacy:** `M7.09.r.failures` · **Parent:** `M7.09` · **FR:** FR18 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Validation failure report,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.09.r.manifest.
**When** выполнен ограниченный результат `M7.09.r.failures` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Повреждённый элемент точно идентифицируется без записи.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-028 / M7.09.r.manifest.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 227](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.30: Forward export schema

**ID:** `8-030` · **Legacy:** `M7.10.r.schema` · **Parent:** `M7.10` · **FR:** FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Forward export schema,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.09.
**When** выполнен ограниченный результат `M7.10.r.schema` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Переносимые поля и формат документированы.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-029 / M7.09.r.failures, 8-028 / M7.09.r.manifest, 8-026 / M7.09.r.public-read.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 228](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.31: Full export

**ID:** `8-031` · **Legacy:** `M7.10.r.complete` · **Parent:** `M7.10` · **FR:** FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Full export,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.10.r.schema.
**When** выполнен ограниченный результат `M7.10.r.complete` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Export counts/hashes совпали с source manifest.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-030 / M7.10.r.schema.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 229](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.32: Unsupported row/error

**ID:** `8-032` · **Legacy:** `M7.10.r.unsupported` · **Parent:** `M7.10` · **FR:** FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Unsupported row/error,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.10.r.schema.
**When** выполнен ограниченный результат `M7.10.r.unsupported` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Неизвестные данные не теряются молча.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-030 / M7.10.r.schema.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 230](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.33: Reverse TS schema mapping

**ID:** `8-033` · **Legacy:** `M7.11.r.mapping` · **Parent:** `M7.11` · **FR:** FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reverse TS schema mapping,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.10.
**When** выполнен ограниченный результат `M7.11.r.mapping` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Каждая новая Rust row отображена или явно rejected.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-031 / M7.10.r.complete, 8-030 / M7.10.r.schema, 8-032 / M7.10.r.unsupported.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 231](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.34: TS reads new Rust writes

**ID:** `8-034` · **Legacy:** `M7.11.r.readback` · **Parent:** `M7.11` · **FR:** FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want TS reads new Rust writes,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.11.r.mapping.
**When** выполнен ограниченный результат `M7.11.r.readback` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все подтверждённые новые записи видны TS.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-033 / M7.11.r.mapping.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 232](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.35: Reverse unsupported writes

**ID:** `8-035` · **Legacy:** `M7.11.r.unsupported` · **Parent:** `M7.11` · **FR:** FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reverse unsupported writes,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.11.r.mapping.
**When** выполнен ограниченный результат `M7.11.r.unsupported` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Ошибка явная, предыдущие записи сохранены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-033 / M7.11.r.mapping.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 233](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.36: Reverse export→TS read

**ID:** `8-036` · **Legacy:** `M7.12.r.reverse-read` · **Parent:** `M7.12` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Reverse export→TS read,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.11, M7.12.r.rust-write.
**When** выполнен ограниченный результат `M7.12.r.reverse-read` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** TS видит каждую новую запись.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-033 / M7.11.r.mapping, 8-034 / M7.11.r.readback, 8-035 / M7.11.r.unsupported, 8-027 / M7.12.r.rust-write.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 236](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.37: Rollback with new writes

**ID:** `8-037` · **Legacy:** `M7.12.r.rollback` · **Parent:** `M7.12` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Rollback with new writes,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.12.r.reverse-read.
**When** выполнен ограниченный результат `M7.12.r.rollback` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Возврат не теряет новые записи; replay/merge воспроизводим.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-036 / M7.12.r.reverse-read.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 237](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.38: External side-effect reconciliation

**ID:** `8-038` · **Legacy:** `M7.12.r.external-effects` · **Parent:** `M7.12` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want External side-effect reconciliation,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.12.r.rollback.
**When** выполнен ограниченный результат `M7.12.r.external-effects` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Неопределённые эффекты перечислены и разрешены до rehearsal acceptance.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-037 / M7.12.r.rollback.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 238](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.39: Full success corpus

**ID:** `8-039` · **Legacy:** `M7.13.r.corpus` · **Parent:** `M7.13` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Full success corpus,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.01–12.
**When** выполнен ограниченный результат `M7.13.r.corpus` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все migration cases accepted.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-001 / M7.01.r01, 8-002 / M7.01.r02, 8-003 / M7.02.r01, 8-004 / M7.02.r02, 8-005 / M7.02.r03, 8-006 / M7.03.r01, 8-007 / M7.03.r02, 8-008 / M7.03.r03, 8-011 / M7.04.r.events, 8-010 / M7.04.r.messages, 8-017 / M7.04.r.projections, 8-009 / M7.04.r.session, 8-012 / M7.05.r.blobs, 8-024 / M7.05.r.render, 8-018 / M7.05.r.state, 8-019 / M7.06.r.instances, 8-014 / M7.06.r.options, 8-013 / M7.06.r.storage, 8-020 / M7.07.r.conflicts, 8-021 / M7.07.r.controls, 8-015 / M7.07.r.pending, 8-022 / M7.08.r.attempts, 8-016 / M7.08.r.claims, 8-023 / M7.08.r.jobs, 8-029 / M7.09.r.failures, 8-028 / M7.09.r.manifest, 8-026 / M7.09.r.public-read, 8-031 / M7.10.r.complete, 8-030 / M7.10.r.schema, 8-032 / M7.10.r.unsupported, 8-033 / M7.11.r.mapping, 8-034 / M7.11.r.readback, 8-035 / M7.11.r.unsupported, 8-025 / M7.12.r.backup-import, 8-038 / M7.12.r.external-effects, 8-036 / M7.12.r.reverse-read, 8-037 / M7.12.r.rollback, 8-027 / M7.12.r.rust-write.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 239](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.40: Failure/rollback corpus

**ID:** `8-040` · **Legacy:** `M7.13.r.failure` · **Parent:** `M7.13` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Failure/rollback corpus,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.13.r.corpus.
**When** выполнен ограниченный результат `M7.13.r.failure` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Corruption и rollback cases accepted; новые записи сохранены.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-039 / M7.13.r.corpus.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 240](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Story 8.41: M7 act

**ID:** `8-041` · **Legacy:** `M7.13.r.acceptance` · **Parent:** `M7.13` · **FR:** FR18, FR19 · **Статус:** `planned`.

As a пользователь OpenCode,
I want M7 act,
So that пользователь переносит versioned данные, делает новые записи и возвращается на TS с их сохранением.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.13.r.corpus/failure.
**When** выполнен ограниченный результат `M7.13.r.acceptance` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Evidence/review clear на полном dataset manifest.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 8-039 / M7.13.r.corpus.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 241](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/target/continuation-worktree/rust/cli/src/agent.rs`, `rust/e2e/fixtures/`, `specs/rust-migration-tasks.md`.

### Шаблоны семейств — не исполняемые истории

| Legacy pattern | Результат после уточнения inventory | Источник |
| --- | --- | --- |
| `M7.01.r.<schema-id>.mapping` | Mapping одной версии | `specs/rust-atomic-plan-m5-m8.md:201` |

## Epic 9: Rust устанавливается и становится основным backend

Пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Legacy phase:** `M8`. **Историй:** 44. **FR:** FR21, FR22. Все NFR обязательны в относящемся scope.

### Story 9.1: Platform inventory manifest

**ID:** `9-001` · **Legacy:** `M8.01.r000` · **Parent:** `M8.01` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Platform inventory manifest,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.36.
**When** выполнен ограниченный результат `M8.01.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Все M0.36 OS/arch keyed и имеют runner/runtime target.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.36.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 249](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.2: Installed rollback rehearsal

**ID:** `9-002` · **Legacy:** `M8.07.r.repro` · **Parent:** `M8.07` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Installed rollback rehearsal,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.07.r.artifact/data-rollback.
**When** выполнен ограниченный результат `M8.07.r.repro` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Steps reproduce from installed package.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M8.07.r.artifact.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 270](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.3: Performance metric/environment manifest

**ID:** `9-003` · **Legacy:** `M8.08.r000` · **Parent:** `M8.08` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Performance metric/environment manifest,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0.62.
**When** выполнен ограниченный результат `M8.08.r000` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** M0.62 metric IDs, limits, machine/runtime/load conditions frozen before measurement.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M0.62.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 271](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.4: Aggregate performance report

**ID:** `9-004` · **Legacy:** `M8.08.r.comparison` · **Parent:** `M8.08` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Aggregate performance report,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: All M8.08.r.<metric-id>.
**When** выполнен ограниченный результат `M8.08.r.comparison` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Every metric has result; no absent metric implied PASS.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** M8.08.r.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 273](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.5: Transport suite

**ID:** `9-005` · **Legacy:** `M8.09.r.transport` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Transport suite,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.
**When** выполнен ограниченный результат `M8.09.r.transport` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** HTTP/SSE/RPC/PTY cases pass.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 276](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.6: Consumer suite

**ID:** `9-006` · **Legacy:** `M8.09.r.consumer` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Consumer suite,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.
**When** выполнен ограниченный результат `M8.09.r.consumer` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Web/TUI/Desktop/SDK/ACP cases pass.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 277](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.7: Migration suite

**ID:** `9-007` · **Legacy:** `M8.09.r.migration` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Migration suite,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.
**When** выполнен ограниченный результат `M8.09.r.migration` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Import/export/rollback cases pass.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 278](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.8: Canary manifest

**ID:** `9-008` · **Legacy:** `M8.11.r.criteria` · **Parent:** `M8.11` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Canary manifest,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6–8.10.
**When** выполнен ограниченный результат `M8.11.r.criteria` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Success/stop/rollback criteria approved before rollout.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** нет незавершённых внутренних predecessors; действуют входные gates этапа.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 286](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.9: Bun runtime install

**ID:** `9-009` · **Legacy:** `M8.02.r01` · **Parent:** `M8.02` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Bun runtime install,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.01.
**When** выполнен ограниченный результат `M8.02.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Совместимый pinned Bun встроен/устанавливается.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-001 / M8.01.r000.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 252](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.10: Platform suite

**ID:** `9-010` · **Legacy:** `M8.09.r.platform` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Platform suite,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.01.
**When** выполнен ограниченный результат `M8.09.r.platform` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each M8.01 platform job ran, not merely configured.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-001 / M8.01.r000.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 279](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.11: TUI HTTP proxy cleanup exception

**ID:** `9-011` · **Legacy:** `M8.09.r.proxy-cleanup` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want TUI HTTP proxy cleanup exception,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M4.07.a, M8.09.r.consumer.
**When** выполнен ограниченный результат `M8.09.r.proxy-cleanup` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** M4.07.a cleanup exception resolved and regression passes.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-006 / M8.09.r.consumer.
**Остальные source gates:** M4.07.a.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 281](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.12: Limited canary

**ID:** `9-012` · **Legacy:** `M8.11.r.rollout` · **Parent:** `M8.11` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Limited canary,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.11.r.criteria.
**When** выполнен ограниченный результат `M8.11.r.rollout` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Only manifest-selected cohort runs and signals recorded.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-008 / M8.11.r.criteria.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 287](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.13: JS assets packaging

**ID:** `9-013` · **Legacy:** `M8.02.r02` · **Parent:** `M8.02` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want JS assets packaging,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.02.r01.
**When** выполнен ограниченный результат `M8.02.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Assets находятся по установленным путям.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-009 / M8.02.r01.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 253](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.14: No-checkout launch

**ID:** `9-014` · **Legacy:** `M8.02.r03` · **Parent:** `M8.02` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want No-checkout launch,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.02.r01–02.
**When** выполнен ограниченный результат `M8.02.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Старт без dev repository успешен.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-009 / M8.02.r01, 9-013 / M8.02.r02.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 254](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.15: OpenTUI assets

**ID:** `9-015` · **Legacy:** `M8.03.r.opentui` · **Parent:** `M8.03` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want OpenTUI assets,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.02.
**When** выполнен ограниченный результат `M8.03.r.opentui` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Installed UI launches and renders.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-009 / M8.02.r01, 9-013 / M8.02.r02, 9-014 / M8.02.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 255](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.16: Electron assets

**ID:** `9-016` · **Legacy:** `M8.03.r.electron` · **Parent:** `M8.03` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Electron assets,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.02.
**When** выполнен ограниченный результат `M8.03.r.electron` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Desktop starts from packaged assets.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-009 / M8.02.r01, 9-013 / M8.02.r02, 9-014 / M8.02.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 256](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.17: Native dependencies

**ID:** `9-017` · **Legacy:** `M8.03.r.native` · **Parent:** `M8.03` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Native dependencies,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.01, M8.02.
**When** выполнен ограниченный результат `M8.03.r.native` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each required addon loads on declared platform.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-001 / M8.01.r000, 9-009 / M8.02.r01, 9-013 / M8.02.r02, 9-014 / M8.02.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 257](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.18: Retained assets

**ID:** `9-018` · **Legacy:** `M8.03.r.retained` · **Parent:** `M8.03` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Retained assets,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.02.
**When** выполнен ограниченный результат `M8.03.r.retained` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Required compatible assets exist and load.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-009 / M8.02.r01, 9-013 / M8.02.r02, 9-014 / M8.02.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 258](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.19: Plugins/runtime docs

**ID:** `9-019` · **Legacy:** `M8.10.r02` · **Parent:** `M8.10` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Plugins/runtime docs,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5, M8.02.
**When** выполнен ограниченный результат `M8.10.r02` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Compatibility/runtime behavior documented.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-009 / M8.02.r01, 9-013 / M8.02.r02, 9-014 / M8.02.r03.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 283](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.20: Clean install/path/permissions

**ID:** `9-020` · **Legacy:** `M8.04.r.clean-install` · **Parent:** `M8.04` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Clean install/path/permissions,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.01–03.
**When** выполнен ограниченный результат `M8.04.r.clean-install` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Fresh account installs and paths/modes match delivery spec.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-001 / M8.01.r000, 9-009 / M8.02.r01, 9-013 / M8.02.r02, 9-014 / M8.02.r03, 9-016 / M8.03.r.electron, 9-017 / M8.03.r.native, 9-015 / M8.03.r.opentui, 9-018 / M8.03.r.retained.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 259](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.21: Channels

**ID:** `9-021` · **Legacy:** `M8.04.r.channels` · **Parent:** `M8.04` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Channels,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.04.r.clean-install.
**When** выполнен ограниченный результат `M8.04.r.channels` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each declared release channel selects expected artifacts.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-020 / M8.04.r.clean-install.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 260](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.22: Offline installed start

**ID:** `9-022` · **Legacy:** `M8.04.r.offline-start` · **Parent:** `M8.04` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Offline installed start,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.04.r.clean-install.
**When** выполнен ограниченный результат `M8.04.r.offline-start` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Starts without dev checkout/network dependency.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-020 / M8.04.r.clean-install.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 261](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.23: Binary/host/assets update

**ID:** `9-023` · **Legacy:** `M8.05.r.update` · **Parent:** `M8.05` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Binary/host/assets update,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6.11, M8.04.
**When** выполнен ограниченный результат `M8.05.r.update` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** All packaged components advance to compatible version.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-021 / M8.04.r.channels, 9-020 / M8.04.r.clean-install, 9-022 / M8.04.r.offline-start.
**Остальные source gates:** M6.11.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 262](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.24: Service removal

**ID:** `9-024` · **Legacy:** `M8.06.r.service` · **Parent:** `M8.06` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Service removal,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.04.
**When** выполнен ограниченный результат `M8.06.r.service` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Owned service/process stopped.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-021 / M8.04.r.channels, 9-020 / M8.04.r.clean-install, 9-022 / M8.04.r.offline-start.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 265](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.25: Install/start docs

**ID:** `9-025` · **Legacy:** `M8.10.r01` · **Parent:** `M8.10` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Install/start docs,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.04.
**When** выполнен ограниченный результат `M8.10.r01` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Instructions match installed artifact.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-021 / M8.04.r.channels, 9-020 / M8.04.r.clean-install, 9-022 / M8.04.r.offline-start.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 282](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.26: Service/schema compatibility

**ID:** `9-026` · **Legacy:** `M8.05.r.schema` · **Parent:** `M8.05` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Service/schema compatibility,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7, M8.05.r.update.
**When** выполнен ограниченный результат `M8.05.r.schema` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Existing data upgraded or rejected before destructive action.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-023 / M8.05.r.update.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 263](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.27: Interrupted update recovery

**ID:** `9-027` · **Legacy:** `M8.05.r.interrupted` · **Parent:** `M8.05` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Interrupted update recovery,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.05.r.update.
**When** выполнен ограниченный результат `M8.05.r.interrupted` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Failed update leaves prior working version launchable.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-023 / M8.05.r.update.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 264](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.28: Owned artifact removal

**ID:** `9-028` · **Legacy:** `M8.06.r.artifacts` · **Parent:** `M8.06` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Owned artifact removal,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.06.r.service.
**When** выполнен ограниченный результат `M8.06.r.artifacts` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Only application-owned files removed.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-024 / M8.06.r.service.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 266](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.29: User data preservation

**ID:** `9-029` · **Legacy:** `M8.06.r.user-data` · **Parent:** `M8.06` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want User data preservation,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.06.r.artifacts.
**When** выполнен ограниченный результат `M8.06.r.user-data` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Baseline user-data policy honored byte-for-byte where required.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-028 / M8.06.r.artifacts.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 267](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.30: Installed artifact rollback

**ID:** `9-030` · **Legacy:** `M8.07.r.artifact-rollback` · **Parent:** `M8.07` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Installed artifact rollback,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7, M8.05.
**When** выполнен ограниченный результат `M8.07.r.artifact-rollback` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Prior version restored from package.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-027 / M8.05.r.interrupted, 9-026 / M8.05.r.schema, 9-023 / M8.05.r.update.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 268](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.31: Data rollback after new Rust writes

**ID:** `9-031` · **Legacy:** `M8.07.r.data-rollback` · **Parent:** `M8.07` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Data rollback after new Rust writes,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7.12, M8.07.r.artifact-rollback.
**When** выполнен ограниченный результат `M8.07.r.data-rollback` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** New writes survive through reverse/replay; no old-backup data loss.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-030 / M8.07.r.artifact-rollback.
**Остальные source gates:** M7.12.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 269](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.32: Deterministic suite

**ID:** `9-032` · **Legacy:** `M8.09.r.deterministic` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Deterministic suite,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M6/M7, M8.01–08.
**When** выполнен ограниченный результат `M8.09.r.deterministic` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Required deterministic checks pass on release candidate.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-001 / M8.01.r000, 9-009 / M8.02.r01, 9-013 / M8.02.r02, 9-014 / M8.02.r03, 9-016 / M8.03.r.electron, 9-017 / M8.03.r.native, 9-015 / M8.03.r.opentui, 9-018 / M8.03.r.retained, 9-021 / M8.04.r.channels, 9-020 / M8.04.r.clean-install, 9-022 / M8.04.r.offline-start, 9-027 / M8.05.r.interrupted, 9-026 / M8.05.r.schema, 9-023 / M8.05.r.update, 9-028 / M8.06.r.artifacts, 9-024 / M8.06.r.service, 9-029 / M8.06.r.user-data, 9-030 / M8.07.r.artifact-rollback, 9-031 / M8.07.r.data-rollback, 9-002 / M8.07.r.repro, 9-004 / M8.08.r.comparison, 9-003 / M8.08.r000.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 274](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.33: Migration/rollback docs

**ID:** `9-033` · **Legacy:** `M8.10.r03` · **Parent:** `M8.10` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Migration/rollback docs,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M7, M8.07.
**When** выполнен ограниченный результат `M8.10.r03` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Steps verified against M7/M8.07 rehearsal.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-030 / M8.07.r.artifact-rollback, 9-031 / M8.07.r.data-rollback, 9-002 / M8.07.r.repro.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 284](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.34: Canary stop/rollback

**ID:** `9-034` · **Legacy:** `M8.11.r.rollback` · **Parent:** `M8.11` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Canary stop/rollback,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.11.r.rollout, M8.07.
**When** выполнен ограниченный результат `M8.11.r.rollback` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Stop threshold triggers tested restore path.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-030 / M8.07.r.artifact-rollback, 9-031 / M8.07.r.data-rollback, 9-002 / M8.07.r.repro, 9-012 / M8.11.r.rollout.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 288](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.35: Plugin suite

**ID:** `9-035` · **Legacy:** `M8.09.r.plugins` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Plugin suite,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M5, M8.09.r.deterministic.
**When** выполнен ограниченный результат `M8.09.r.plugins` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Required unchanged plugin cases pass.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-032 / M8.09.r.deterministic.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 275](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.36: M0–M7 and M8.01–11 gate check

**ID:** `9-036` · **Legacy:** `M8.12.r.gates` · **Parent:** `M8.12` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want M0–M7 and M8.01–11 gate check,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M0–M8.11.
**When** выполнен ограниченный результат `M8.12.r.gates` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Every parent evidence pointer accepted on same candidate.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-008 / M8.11.r.criteria, 9-034 / M8.11.r.rollback, 9-012 / M8.11.r.rollout.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 289](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.37: Live smoke

**ID:** `9-037` · **Legacy:** `M8.09.r.live-smoke` · **Parent:** `M8.09` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Live smoke,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.09.r.* suites.
**When** выполнен ограниченный результат `M8.09.r.live-smoke` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Bounded installed candidate smoke and evidence recorded.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-006 / M8.09.r.consumer, 9-032 / M8.09.r.deterministic, 9-007 / M8.09.r.migration, 9-010 / M8.09.r.platform, 9-035 / M8.09.r.plugins, 9-011 / M8.09.r.proxy-cleanup, 9-005 / M8.09.r.transport.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 280](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.38: Rust default switch

**ID:** `9-038` · **Legacy:** `M8.12.r.default` · **Parent:** `M8.12` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Rust default switch,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.12.r.gates.
**When** выполнен ограниченный результат `M8.12.r.default` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Default launches Rust and existing consumer smoke works.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-036 / M8.12.r.gates.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 290](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.39: Limits/diagnostics docs

**ID:** `9-039` · **Legacy:** `M8.10.r04` · **Parent:** `M8.10` · **FR:** FR21 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Limits/diagnostics docs,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.09.
**When** выполнен ограниченный результат `M8.10.r04` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Known limits and troubleshooting reflect tested behavior.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-006 / M8.09.r.consumer, 9-032 / M8.09.r.deterministic, 9-037 / M8.09.r.live-smoke, 9-007 / M8.09.r.migration, 9-010 / M8.09.r.platform, 9-035 / M8.09.r.plugins, 9-011 / M8.09.r.proxy-cleanup, 9-005 / M8.09.r.transport.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 285](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.40: Switch rollback confirmation

**ID:** `9-040` · **Legacy:** `M8.12.r.rollback` · **Parent:** `M8.12` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Switch rollback confirmation,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.12.r.default, M7.
**When** выполнен ограниченный результат `M8.12.r.rollback` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Previous working path restored with new data reconciled.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-038 / M8.12.r.default.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 291](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.41: M8 acceptance act

**ID:** `9-041` · **Legacy:** `M8.12.r.act` · **Parent:** `M8.12` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want M8 acceptance act,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.12.r.rollback.
**When** выполнен ограниченный результат `M8.12.r.act` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Switch and rollback evidence/review accepted.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-040 / M8.12.r.rollback.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 292](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.42: Replaced TS backend path inventory

**ID:** `9-042` · **Legacy:** `M8.13.r.inventory` · **Parent:** `M8.13` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Replaced TS backend path inventory,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.12.
**When** выполнен ограниченный результат `M8.13.r.inventory` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Each path classified retained/delete with consumer/dependency evidence.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-041 / M8.12.r.act, 9-038 / M8.12.r.default, 9-036 / M8.12.r.gates, 9-040 / M8.12.r.rollback.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 293](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.43: Remove replaced backend paths

**ID:** `9-043` · **Legacy:** `M8.13.r.delete` · **Parent:** `M8.13` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Remove replaced backend paths,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.13.r.inventory.
**When** выполнен ограниченный результат `M8.13.r.delete` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Only approved replaced paths removed; UI/Bun/compatibility retained.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-042 / M8.13.r.inventory.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 294](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Story 9.44: Post-removal regression

**ID:** `9-044` · **Legacy:** `M8.13.r.regression` · **Parent:** `M8.13` · **FR:** FR22 · **Статус:** `planned`.

As a пользователь OpenCode,
I want Post-removal regression,
So that пользователь получает установленную платформенную поставку с измеренным performance, безопасным update и rollback.

**Acceptance Criteria:**

**Given** выполнены обязательные входные условия: M8.13.r.delete.
**When** выполнен ограниченный результат `M8.13.r.regression` на соответствующей публичной поверхности или установлен достаточный источник К/Н для reference.
**Then** Required suites pass on deletion candidate.
**And** результаты/error/эффекты/cleanup сохранены в требуемом source scope, никакой более широкий parent/phase не принят автоматически; применяются SPEC и глобальные NFR.

**Зависимости историй:** 9-043 / M8.13.r.delete.
**Остальные source gates:** входные gates этапа.
**Источник:** [specs/rust-atomic-plan-m5-m8.md, строка 295](../../specs/rust-atomic-plan-m5-m8.md).
**Поверхности для brief:** `rust/Cargo.toml`, `rust/cli/Cargo.toml`, `.github/workflows/rust.yml`, `rust/tools/bootstrap.ts`.

### Шаблоны семейств — не исполняемые истории

| Legacy pattern | Результат после уточнения inventory | Источник |
| --- | --- | --- |
| `M8.01.r.<os-arch>.build` | Сборка одной платформы | `specs/rust-atomic-plan-m5-m8.md:250` |
| `M8.01.r.<os-arch>.runtime` | Запуск одной платформы | `specs/rust-atomic-plan-m5-m8.md:251` |
| `M8.08.r.<metric-id>` | One performance metric | `specs/rust-atomic-plan-m5-m8.md:272` |

## Сохранённые принятые родители

| Legacy ID | Принятый результат |
| --- | --- |
| `M0.01` | Закрыть текущий debug early-startup профиль v1.0.1 |
| `M0.02` | Составить конечную матрицу оставшихся CLI-профилей |
| `M0.03` | Зафиксировать запуск root/TUI |
| `M0.04` | Зафиксировать `mcp add` |
| `M0.05` | Зафиксировать `mcp auth` |
| `M0.06` | Зафиксировать `mcp list` |
| `M0.07` | Зафиксировать `mcp logout` |
| `M0.08` | Зафиксировать `session list` |
| `M0.09` | Зафиксировать `session export` |
| `M0.10` | Зафиксировать `session import` |
| `M0.11` | Зафиксировать `session delete` |
| `M0.12` | Зафиксировать `run` |
| `M0.13` | Зафиксировать `mini` |
| `M0.14` | Зафиксировать `serve` |
| `M0.15` | Зафиксировать `api` |
| `M0.16` | Зафиксировать `acp` |
| `M0.17` | Зафиксировать `models` |
| `M0.18` | Зафиксировать `pair` |
| `M0.19` | Зафиксировать `reload` |
| `M0.20` | Зафиксировать `stats` |
| `M0.21` | Зафиксировать `upgrade`/alias `update` |
| `M0.22` | Зафиксировать `uninstall` |
| `M0.23` | Закрыть недостающие service-профили |
| `M0.24` | Закрыть недостающие auth-профили CLI |
| `M0.25` | Зафиксировать холодную инвентаризацию plugin CLI |
| `M0.26` | Зафиксировать удалённое разрешение plugin CLI |
| `M0.27` | Закрыть оставшиеся debug-профили |
| `M0.28` | Зафиксировать framework globals |
| `M0.29` | Зафиксировать общие правила CLI options |
| `M0.31` | Закрыть публичный provider/media inventory |
| `M1.01` | Cargo/toolchain/lock/bootstrap |
| `M1.02` | Rust supervisor ↔ Bun protocol |
| `M1.03` | Promise/Effect synchronous editors |
| `M1.04` | AI handles/stream/cancel |
| `M1.05` | Explicit instances и reentrant SDK |
| `M1.06` | Legacy tools/hooks proof |
| `M1.07` | Crash/cancel/lifetime proof |
| `M1.08` | TUI plugin proof |
| `M1.09` | Embedded/Workerd архитектурное решение |
| `M1.10` | Акт готовности моста |
| `M4.02` | Search |
| `M4.03` | Edit/write |
| `M4.04` | Apply patch |

Их bounded акты и точные ограничения сохраняются. M1 readiness, text-only TUI MVP, исторический repair и принятые M4 результаты не выдаются за полный M2/M3/M4/M5/M6. Будущие collaboration/Git/Air не включены в эти девять эпиков.

## Итоговая проверка

Структурная проверка PASS:551 уникальный story ID,25FR,743source rows и193parents сохранены; forward story edges0, cycles0; As a/I want/So that и Given/When/Then присутствуют во всех историях.

**Readiness: draft,4 проверки открыты.** Q1 performance(M0.62), Q2 platforms(M0.36), Q3 реальный plugin corpus(M0.53/.54), inventory-dependent family concretization. Это не ready-for-dev всего переноса. Открытые условия сохранены в [validation.json](rust-migration/validation.json). SPEC, task attempt counters и paused goal не изменены; реализация не выполнялась.
