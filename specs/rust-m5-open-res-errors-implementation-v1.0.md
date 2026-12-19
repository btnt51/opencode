# Реализация M5.03.r.open-responses.errors v1.0

Группа 60, база f7e2f009e8, pin 0cb1d0f04e. Provider.error назначает две общие проверки, stream.cancel задан кодом без отдельного наблюдения. EC01 и xAI WS вне группы.
NE01. Повторить проверки кодов и 429. Source getter code соответствует provider_code.
NE02–03. Проверить настоящий HTTP 400, отсутствие повторов и скрытие отражённого ключа.
NE04–05. Проверить остановку через Break, TCP до release, восстановление, завершение дочернего теста и уборку. 3/10/40 с применяются только для защиты тестов. Только тесты. Production не изменять, публичные несоответствия вернуть координатору. Новый запуск Original не нужен.

## Публичный контракт M5.03.r.open-responses.errors v1.0

NE01. Координатор повторяет без изменений classify_failure_preserves_public_provider_and_transport_codes и rate_limit_bodies_are_classified_without_retry_and_recover в openai_chat_errors. Сохранить исходные provider/transport codes, три 429 тела, RateLimit, retryable, retry-after и отсутствие context-overflow/авторетрая.

NE02. Публичный opencode_rust::openai_responses::generate, loopback POST /v1/responses, Bearer test, caller
{"model":{"id":"fixture-model","provider":"neutral-fixture","route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}},"prompt":"Hello"}
Для HTTP 400 {"error":{"code":"fixture_invalid","message":"Fixture invalid"}} ожидать code PROVIDER_FAILED, reason InvalidRequest, status 400, provider_code fixture_invalid, is_retryable false, безопасное message с исходным текстом. Автоматического повтора нет.

NE03. Отдельный профиль с уникальным синтетическим API key возвращает HTTP 400 {"error":{"message":"ФАКТИЧЕСКИЙ_КЛЮЧ"}}. Проверить отсутствие ключа во всех публичных полях ошибки, Display и Debug, включая safe_body. Прежние Bearer/OAuth контроли сохранить.

NE04. Публичный openai_responses::stream с тем же baseline selector. После реального POST сервер отправляет HTTP 200 chunked SSE
{"type":"response.output_item.added","item":{"type":"message","id":"msg_cancel"}}
{"type":"response.output_text.delta","item_id":"msg_cancel","delta":"Hello"}
Удерживать TCP без terminal. Callback при первом событии возвращает ControlFlow::Break(()). Точные события [{"type":"step-start","index":0}]. Результат Ok(()), сервер наблюдает EOF/reset за 3 с без release и terminal. Следующий явный generate получает added/delta/done/completed для Recovered, HTTP /v1/responses, правильный Bearer, namespace openresponses, без дополнительного запроса.

NE05. Собственный дочерний тест завершить и дождаться за 10 с, общий watchdog 40 с. После закрытия собственного listener проверить ECONNREFUSED и удалить только принадлежащий тесту каталог после успешного создания. Писать только rust/cli/tests/open_responses_errors.rs и при необходимости rust/cli/tests/support/chat_error_checks.rs. Можно параметризовать Responses frames при сохранении прежних Chat сценариев и проверок. Без новых fixtures/env. Координатор запустит из product rust/cli
```sh
cargo test --release --locked --offline --test open_responses_errors --test open_responses_text --test open_responses_tools --test open_responses_usage_cache --test open_responses_reasoning_continuation --test openai_chat_errors
python3 tests/test_open_responses_product.py -v
```
