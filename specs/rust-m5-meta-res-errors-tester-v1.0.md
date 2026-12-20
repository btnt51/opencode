# Публичный контракт M5.03.r.meta-responses.errors v1.0

ME01. Координатор повторяет без изменений classify_failure_preserves_public_provider_and_transport_codes и rate_limit_bodies_are_classified_without_retry_and_recover в openai_chat_errors. Сохранить исходные provider/transport codes, три 429 тела, RateLimit, retryable, retry-after и отсутствие context-overflow/авторетрая.

ME02. Публичный opencode_rust::openai_responses::generate, loopback POST /v1/responses, Bearer test, caller
{"model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-responses"}},"prompt":"Hello"}
Для HTTP 400 {"error":{"code":"fixture_invalid","message":"Fixture invalid"}} ожидать code PROVIDER_FAILED, reason InvalidRequest, status 400, provider_code fixture_invalid, is_retryable false, безопасное message с исходным текстом. Автоматического повтора нет.

ME03. Отдельный профиль с уникальным синтетическим API key возвращает HTTP 400 {"error":{"message":"ФАКТИЧЕСКИЙ_КЛЮЧ"}}. Проверить отсутствие ключа во всех публичных полях ошибки, Display и Debug, включая safe_body. Прежние Bearer/OAuth контроли сохранить.

ME04. Публичный openai_responses::stream с тем же baseline selector. После реального POST сервер отправляет HTTP 200 chunked SSE
{"type":"response.output_item.added","item":{"type":"message","id":"msg_cancel"}}
{"type":"response.output_text.delta","item_id":"msg_cancel","delta":"Hello"}
Удерживать TCP без terminal. Callback при первом событии возвращает ControlFlow::Break(()). Точные события [{"type":"step-start","index":0}]. Результат Ok(()), сервер наблюдает EOF/reset за 3 с без release и terminal. Следующий явный generate получает added/delta/done/completed для Recovered, HTTP /v1/responses, правильный Bearer, namespace meta, без дополнительного запроса.

ME05. Собственный дочерний тест завершить и дождаться за 10 с, общий watchdog 40 с. После закрытия собственного listener проверить ECONNREFUSED и удалить только принадлежащий тесту каталог после успешного создания. Писать только rust/cli/tests/meta_responses_errors.rs и при необходимости rust/cli/tests/support/chat_error_checks.rs. Можно параметризовать Responses frames при сохранении прежних Chat сценариев и проверок. Без новых fixtures/env. Координатор запустит из product rust/cli
```sh
cargo test --release --locked --offline --test meta_responses_errors --test meta_responses_text --test meta_responses_tools --test meta_responses_usage_cache --test meta_responses_reasoning_continuation --test open_responses_errors --test openai_chat_errors
python3 tests/test_meta_responses_product.py -v
```

Во всех фактических POST проверить Bearer и defaults store:false, include:["reasoning.encrypted_content"], stream:true, модель muse-spark-1.3. Сервер не отправляет завершающий chunk до наблюдения EOF/reset. Тайм-аут не подтверждает закрытия. Принудительное завершение watchdog не засчитывать как успешную уборку. Только loopback. Указанные сроки ограничивают тест.
