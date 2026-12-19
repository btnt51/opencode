# Реализация M5.03.r.open-responses.reasoning-continuation v1.0

Группа 61, база 9e079e889d, pin 0cb1d0f04e. Reasoning имеет два общих назначения, continuation задан кодом без отдельного наблюдения. Нет EC01 или требования incremental WS.
NR01. Повторить openai_chat_usage_cache::from_events_preserves_reasoning_order_and_finish_usage_precedence и authoritative end из openai_chat_reasoning_continuation.
NR02–03. Проверить через HTTP/SSE итоговый assistant из from_events и настоящий replay summary, item ID и opaque encrypted content в новом запросе.
NR04–05. Полный stateless HTTP replay. Без WS checkpoint, повторов или хранения Session. Сохранить NT/NK/NU, XAI/OpenAI, namespace, M4, auth/redaction и bounds. Только тесты. Production не изменять, публичные несоответствия вернуть координатору. Новый Original не нужен.

## Публичный контракт M5.03.r.open-responses.reasoning-continuation v1.0

NR01. Координатор повторяет без изменений interleaved metadata и authoritative reasoning-end. Разные fragment ID остаются отдельными content parts. Полная строка второго случая First summary.Second summary.

NR02. Публичные opencode_rust::openai_responses::generate и openai_chat::from_events. Caller
{"model":{"id":"fixture-model","provider":"neutral-fixture","route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}},"prompt":"Think"}

Собственный HTTP POST /v1/responses, Bearer test. SSE
```json
{"type":"response.output_item.added","item":{"type":"reasoning","id":"rs_1"}}
{"type":"response.reasoning_summary_text.delta","item_id":"rs_1","summary_index":0,"delta":"Considering."}
{"type":"response.output_item.done","item":{"type":"reasoning","id":"rs_1","encrypted_content":"opaque"}}
{"type":"response.completed","response":{"id":"resp_1"}}
```
Обычные события step-start, reasoning-start/delta/end с id rs_1:0, step-finish, finish. Terminal reason stop, metadata {openresponses:{responseId:"resp_1"}}, usage отсутствует.
Проверяемые поля from_events(result.events)
{"reasoning":"Considering.","text":"","message":{"role":"assistant","content":[{"type":"reasoning","text":"Considering.","providerMetadata":{"openresponses":{"itemId":"rs_1","reasoningEncryptedContent":"opaque"}}}]}}
Не ограничивать весь объект этими полями. Поле reasoning у самого generate не требуется.

NR03. Второй caller содержит исходный user Think, фактическое reduced message и user Continue. Точное input второго настоящего POST
[{"type":"message","role":"user","content":[{"type":"input_text","text":"Think"}]},{"type":"reasoning","id":"rs_1","summary":[{"type":"summary_text","text":"Considering."}],"encrypted_content":"opaque"},{"type":"message","role":"user","content":[{"type":"input_text","text":"Continue"}]}]
Остальные baseline defaults сохраняются. Сервер возвращает текст "Done." с terminal, запрос завершается успешно.

NR04–05. Полный HTTP replay без previous_response_id и WS. Только loopback, синтетические данные, без облака и инструментальных действий. Единственный новый файл rust/cli/tests/open_responses_reasoning_continuation.rs, разрешена публичная обвязка tests без изменения. Координатор из product rust/cli запустит
```sh
cargo test --release --locked --offline --test open_responses_reasoning_continuation --test open_responses_text --test open_responses_tools --test open_responses_usage_cache --test openai_chat_reasoning_continuation --test openai_chat_usage_cache --test xai_responses_reasoning_continuation
python3 tests/test_open_responses_product.py -v
```
