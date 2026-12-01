# 4-003 / M3.06.r01 — публичное задание, v1.0

Сначала вернуть план. Временная БД, project directory, локальный провайдер и BUN/HOST. Через JSONL agent либо HTTP serve выполнить session.create, session.prompt и session.history. Для logical профиля задавать --step-accounting logical. Для HTTP доступны /experimental/m2/command и /experimental/m2/events.

- **ST-R01.** Каждый наблюдаемый Physical Attempt соответствует одному primary-запросу модели.
- **ST-R02.** В logical-профиле attempt.started сообщает step, attempt и physicalAttempt. Итоговые steps и physicalAttempts в lastExecution согласованы с запросами.
- **ST-R03.** После echo второй запрос содержит связанный tool result. В истории последовательность user, assistant, tool, assistant.
- **ST-R04.** Проверяются default physical и opt-in logical.

Обычный ответ даёт один Step и один запрос. Для заранее заданного 503→success в logical-профиле ожидаются тройки (1,1,1), (1,2,2), итог steps=1, physicalAttempts=2. Считаются запросы провайдера, не количество SSE fragments. Эти наблюдения не закрывают общий контракт retry, лимитов, recovery или compaction.

Использовать существующие публичные тесты из rust/ с командой python3 -m unittest -v и PYTHONPATH=e2e:
- test_m2a_agent.M2AAgentTests.test_jsonl_create_prompt_history_and_provider_contract
- test_m2a_agent.M2AAgentTests.test_echo_tool_transforms_text_and_persists_pair
- test_m2b_http.M2BHTTPTests.test_sse_execution_history_and_echo_continuation
- test_m3b_retry.M3BRetryTests.test_logical_steps_count_physical_attempts_and_retry_keeps_step
- test_m3d_recovery.M3DRecoveryTests.test_http_retry_preserves_logical_step_and_additive_attempt_events

Координатор передаёт пути/hash кандидата и runtime. Разрешены только указанные public tests, их test helpers и вызовы публичных поверхностей. Исходники приложения не читать. При достаточном покрытии оставить тесты без изменений, иначе указать точный наблюдаемый пробел. Вернуть статусы, число тестов, время и границы доказательства.
