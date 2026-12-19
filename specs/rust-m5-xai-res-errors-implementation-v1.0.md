# Реализация M5.03.r.xai-responses.errors v1.0

6-003.xai-responses.errors, группа 80. Pin 0cb1d0f04e. XE01. Назначение 1415 покрыто ранее принятым прямым WS. XE02. Повторить classify_failure_preserves_public_provider_and_transport_codes и rate_limit_bodies_are_classified_without_retry_and_recover для 1642/1625. Rust provider_code соответствует исходному getter code. XE03–04. Для stream.cancel нет выбранного наблюдения, проверить реальный xAI WS, прекращение по Break, закрытие и последующий успех. XE05. Проверить очистку и прежние регрессии. Статически сверить соответствие на b19c3911ce, запись production не разрешена. При несоответствии вернуть факт координатору. Новый Original не нужен. Тесты пишет отдельный исполнитель, проверяет координатор.

## Публичный контракт M5.03.r.xai-responses.errors v1.0

6-003.xai-responses.errors, группа 80.

XE01. Повторить без изменений xai_responses_websocket_error_is_safe_redacted_and_recoverable из xai_responses_text. Реальный untyped envelope даёт ProviderInternal, сохраняет безопасное тело и не раскрывает отражённый ключ в публичной ошибке. Проверяются последующий успех и отсутствие лишних сообщений и соединений.

XE02. Повторить прежние проверки openai_chat_errors. Публичный provider_code отсутствует для пустого 429, равен model_not_found для соответствующего 404 и ECONNRESET для транспортного кода. Три прежних 429 throttle дают reason RateLimit, is_retryable:true, retry_after_ms:4000, без context-overflow и автоматического повтора. Следующий явный запрос успешен.

XE03. Публичный opencode_rust::openai_responses::stream(base_url, Some("test"), &caller, timeout, callback).await. Caller {"model":{"id":"grok-4.6","provider":"xai","route":{"id":"xai-responses"}},"prompt":"Say hello.","transport":"websocket"}. Собственный loopback peer проверяет /v1/responses, Bearer test, отсутствие openai-beta, получает response.create и отправляет
{"type":"response.created","response":{"id":"resp_ws"}}
{"type":"response.output_text.delta","item_id":"msg_1","delta":"Hi"}
Удерживать соединение без terminal. Callback при первом событии возвращает ControlFlow::Break(()). Точный список событий [{"type":"step-start","index":0}]. Результат Ok(()). Peer наблюдает Close/EOF до terminal без release. Предел ожидания 3 с, не ждать второго callback.

XE04. Следующий явный generate с тем же xAI selector и новым собственным WS получает обычные added/delta/done/completed для текста Recovered. Проверить успех без дополнительных create, HTTP fallback и повторных соединений.

XE05. Дождаться своих server tasks и закрыть sockets/listeners. При использовании дочернего теста прежние ограничения exit 10 с, watchdog 40 с, reap и удаление только успешно созданного собственного каталога. Повторить OpenAI partial consumption отдельно.

Писать только rust/cli/tests/xai_responses_errors.rs. Публичная обвязка прежних тестов rust/cli/tests/ без их изменения разрешена, внешние fixtures/env не нужны. Координатор запускает из rust/cli cargo test --release --locked --offline --test xai_responses_errors --test xai_responses_text --test xai_responses_tools --test xai_responses_usage_cache --test xai_responses_reasoning_continuation --test openai_chat_errors --test openai_responses_text и python3 tests/test_xai_responses_product.py -v.
