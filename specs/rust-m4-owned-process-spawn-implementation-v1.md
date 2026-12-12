# 5-030 / M4.06.r01 — реализация v1

Кандидат `9bb10d9c33`. Process-local lifecycle через публичный JSONL Agent. Поддерживаемый профиль — explicit logical `--tool-policy shell` без configured permission/filesystem/network policy. Профиль без shell, с указанной политикой или приватный TUI adapter отклоняет direct create как `INVALID_REQUEST` до запуска. Прежний foreground model shell сохраняет поведение.

**SPAWN01.** `shell.create {command,cwd?,timeout?}` регистрирует обычную локальную команду и отвечает после подтверждённого OS spawn, пока процесс ещё жив. Result содержит `id:"sh_…"`, исходный command, normalized absolute cwd, пустую metadata, `time.started` в Unix ms и положительный отдельный pid. Handle не равен PID или model call ID. Ошибка запуска не возвращает handle. Cwd по умолчанию — текущий project; явный cwd — absolute existing directory. Timeout ограничен существующим диапазоном shell.

**SPAWN02.** Публичный `shell.get {shellID}` для того же Agent возвращает тот же ID и command до и после естественного завершения. Стабильность относится к lifetime Agent. Unknown handle даёт `NOT_FOUND`. Полная приёмка status/read/stop принадлежит следующим историям.

**SPAWN03.** Регистрировать только собственный process group и проверять завершение. Реальный bounded child читает и обслуживает pipes, естественно завершается после release marker и не оставляет ресурсы. Close прекращает оставшиеся процессы данного Agent и дожидается reap, включая stdin EOF. Disabled create не создаёт side-effect marker. При startup failure не остаётся child handle без владельца.

Переиспользовать spawning/pipes/group/timeout owner в `agent/shell.rs` по необходимости, сохранять прежние foreground events/results. Размещение registry и lifecycle в Native Agent/owned process module. Не вводить PID-targeted public control, TS SessionRunner, HTTP/TUI routes или client code generation.

Original pinned `POST /api/shell` и `GET /api/shell/ID`. Уже принятые shell наблюдения использовали ID, но не сохранили явное равенство returned Info.id. Координатор делает один targeted Original spawn/get/natural exit/delete в owned fixture, сопоставляет schema/result shape и cleanup. Tester owns `rust/e2e/tests/native-process/test_spawn.py`. Обязательны Native positive/disabled/owned close, trusted shell regression, Rust build/fmt/test/clippy, canonical check и ревью.
