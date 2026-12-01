# 4-002 / M3.05.r01 — требования к реализации, v1.0

**SJ-R01.** В активной сессии, владелец которой продолжает работу, resume присоединяется к текущему исполнению. Новый drain, запрос модели и период исполнения не создаются.
**SJ-R02.** Вызов ждёт завершения settlement и получает исход существующего исполнения, включая его штатную ошибку.
**SJ-R03.** Correlation и публичный ответ сохранены. Присоединение не создаёт пользовательский ввод или намерение нового исполнения.

JSONL и авторизованный POST /experimental/m2/command принимают session.resume с sessionID. Успех возвращает correlated ok:true,result:null и HTTP 200. INTERRUPTED соответствует HTTP 409. Публичный библиотечный интерфейс — Coordinator::run(&self,key:&str).

К — 2.3.2, packages/core/src/session/run-coordinator.ts, run для уже действующего исполнения ждёт тот же done. Отображение native resume на SessionExecution.run описано в specs/rust-m2-operation-reference-map.json. Н — specs/rust-m0r6-user-interruption-qualification.json, UI-OWNER, один drain и два ожидающих caller при прерывании. Успех HTTP на Rust ранее проверен корпусом session-regressions-c35, E052, specs/evidence/rust-m2-active-tool-cancel/session-regressions.log.

Производственные пути в continuation-worktree — rust/cli/src/agent/execution.rs и rust/cli/src/session_execution.rs. Проверить привязку исходников и повторить три уже существующих публичных случая из отдельного задания на актуальном кандидате. При подтверждении поведения изменения кода не требуются. Квалифицировать только same-Session join, без ограничений количества ожиданий, объединения wake, recovery и других сессий. Для приёмки нужны фактические результаты, привязка сборки и независимое ревью.
