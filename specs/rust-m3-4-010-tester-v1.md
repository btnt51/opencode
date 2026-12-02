# Публичное задание 4-010 / M3.06.r02 v1

RT-R01. Для локального provider 503 до вывода и следующий success дают (step,attempt,physicalAttempt) (1,1,1), (1,2,2), один retry scheduled. RT-R02. При лимите 1 результат completed, steps=1, physicalAttempts=2, два HTTP запроса. RT-R03. Continuation после echo — следующий Step; один User; request-only constraint не сохраняется в истории.

Использовать существующие test_m3b_retry.M3BRetryTests в rust/e2e: test_logical_steps_count_physical_attempts_and_retry_keeps_step, test_logical_max_one_retry_does_not_consume_another_step, test_retry_then_echo_continuation_keeps_retry_in_step_one, test_final_allowance_retry_keeps_one_request_only_constraint. Перед правкой вернуть план, по умолчанию новые тесты не нужны. Временная DB, provider loopback и фиксированный synthetic echo. Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST.
