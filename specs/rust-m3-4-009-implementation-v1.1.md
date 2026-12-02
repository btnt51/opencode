# 4-009 / M3.05.r04 v1.1 — Location в начале drain

LP-R01. Ключ process-local Coordinator — Session ID. Параллельное resume того же ID присоединяется к активному исполнению.
LP-R02. В начале каждого drain production хранилище разрешает существующую Session и её долговременную Location. Проверить соответствие реально доступному контексту запуска. Регистрация caller не заменяет placement.
LP-R03. Поддерживаемый native профиль закрепляет DB за одним каталогом A. Открытие той же базы с явным другим --directory B выдаёт DIRECTORY_MISMATCH до вызова модели, последующее открытие в A выполняет исходный ожидающий ввод.

Использовать существующие session backing и DB identity.directory. Разрешённые пути во вложенном worktree — rust/cli/src/agent/execution.rs, agent.rs и session_storage.rs, отдельный production module лишь при необходимости. Проверить delayed resolution на реальном пути, восстановление legacy profile и отсутствие DB mutex через await. Не вводить move API, кластеризацию, произвольные directories или test-only controls. Динамическая смена Location находится вне single-location профиля. Эталон 2.3.2 — packages/core/src/session/execution.ts (store.get внутри drain, instances.provide(session)); 4-002/M3C — реальное join. Source review для момента resolution и public observation для reopen/fail-closed. Стандартные Rust и root проверки при изменении production.
