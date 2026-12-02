# Публичное задание 4-011 / M3.06.r03 v1

AR-R01. Пока первый ответ provider удержан, новый steer ждёт продвижения. AR-R02. При лимите 1 новый steer после Step 1 позволяет Step 2 в том же периоде, итог completed/steps=2. AR-R03. Повторный steer ID сохраняет первоначальный текст, результат первого echo предшествует steer и присутствует в следующем запросе.

Из rust/e2e использовать test_m2g_steering.SteeringTests.test_max_steps_reset_echo_once_and_tool_pair_precedes_steer_continuation и test_m2h_parallel.ParallelSessions.test_same_session_steer_joins_full_capacity_and_resets_allowance. Используются публичные JSONL, локальный provider и фиксированный synthetic echo. OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Перед изменениями вернуть план, имеющиеся tests предпочтительны. Сопоставить с результатом 4-007 по V2, если принят.
