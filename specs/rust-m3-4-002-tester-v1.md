# 4-002 / M3.05.r01 — публичное задание, v1.0

Вернуть план до проверки. Используются временные профили и локальный тестовый провайдер.

- **SJ-R01.** Resume работающей сессии присоединяется к её исполнению. Новый drain, период исполнения или запрос к провайдеру не возникает.
- **SJ-R02.** Присоединившийся вызов ожидает завершения settlement и получает тот же success/error.
- **SJ-R03.** Исходный correlation и форма ответа сохранены. Resume не добавляет ввод или исполнение.

Вход JSONL или авторизованного POST /experimental/m2/command — объект с id, op=session.resume и sessionID. Успешный ответ содержит тот же id, ok:true, result:null; HTTP 200. Штатный INTERRUPTED соответствует HTTP 409. Публичный Rust API — opencode_rust::session_execution::Coordinator::run, Hooks и Outcome.

Когда провайдер удерживает исполнение prompt, подтверждённый joiner ожидает; после освобождения провайдера он получает результат исходного периода. Ожидается один запрос к провайдеру. Отдельно проверить удерживаемый settlement и присоединение к ошибке без нового исполнения.

Существующие публичные проверки из rust/ нужного рабочего дерева:

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=e2e python3 -m unittest -v test_m3c_execution.M3CExecutionTests.test_resume_joins_selected_period_and_returns_after_settlement
    cargo test --locked --offline --release -p opencode-rust --test m3c_coordinator same_key_joiners_share_outcome_and_ownership_through_settlement -- --exact
    cargo test --locked --offline --release -p opencode-rust --test m3c_coordinator run_during_failure_settlement_joins_the_same_typed_outcome_without_successor -- --exact

Координатор предоставляет candidate/hash, OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Допускаются test_m3c_execution.py, публичные test dependencies и rust/cli/tests/m3c_coordinator.rs; исходники приложения не читать. При достаточном покрытии оставить существующие тесты без изменений. Отчёт содержит counts/exits/durations и точные границы наблюдения.
