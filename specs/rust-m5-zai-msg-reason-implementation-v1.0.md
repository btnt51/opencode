# Реализация M5.03.r.zai-messages.reasoning-continuation v1.0
Группа 91, база 6df1954f2e, шесть inherited и два shared. ZR01–05. Предположительно test-only. Проверить статически приём signature_delta и передачу подписи через from_events в последующем запросе. Сохранить исходные профили Anthropic и Z.AI, M4, ограничения и redaction. Production rust/cli/src/** только при подтверждённом расхождении. Не менять тесты. Нового Original не требуется. Запуски выполняет координатор.

## Публичный контракт M5.03.r.zai-messages.reasoning-continuation v1.0
Прежние opencode_rust::anthropic_messages::generate и opencode_rust::openai_chat::from_events.
ZR01. Повторить без изменений перечисленные ниже общие проверки и прежние проверки Messages.
ZR02. Первый caller {"model":{"id":"glm-5.3","provider":"zai-coding-plan","route":{"id":"zai-coding-messages"}},"prompt":"Hello","cache":"none","generation":{"maxTokens":20}}. Собственный HTTP/SSE отправляет по порядку
{"type":"message_start","message":{"usage":{"input_tokens":5,"output_tokens":0}}}
{"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":"","signature":""}}
{"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"Thinking"}}
{"type":"content_block_delta","index":0,"delta":{"type":"signature_delta","signature":"opaque"}}
{"type":"content_block_stop","index":0}
{"type":"content_block_start","index":1,"content_block":{"type":"text","text":""}}
{"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"First"}}
{"type":"content_block_stop","index":1}
{"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":4}}
{"type":"message_stop"}
Требовать from_events(first.events).reasoning == "Thinking". Точное .message {"role":"assistant","content":[{"type":"reasoning","text":"Thinking","providerMetadata":{"zai":{"signature":"opaque"}}},{"type":"text","text":"First"}]}. Text First, finish stop/end_turn, reasoning-end сохраняет providerMetadata.zai.signature.
ZR03. Второй caller сохраняет model/cache/generation, заменяет prompt на messages из user("Hello"), фактического собранного assistant и user("Continue"). Сравнить wire messages целиком [{"role":"user","content":[{"type":"text","text":"Hello"}]},{"role":"assistant","content":[{"type":"thinking","thinking":"Thinking","signature":"opaque"},{"type":"text","text":"First"}]},{"role":"user","content":[{"type":"text","text":"Continue"}]}]. Второй ответ обычные Messages text frames "Done", end_turn, message_stop. Требовать "Done", stop/end_turn без tool-call. Ровно два POST.
ZR04. Повторить проверки signed/unsigned и tool-продолжение без изменений.
ZR05. Endpoint /api/anthropic/v1/messages, Bearer synthetic key, anthropic-version 2023-06-01, без beta query и x-api-key. Только новый rust/cli/tests/zai_messages_reasoning_continuation.rs, только loopback и синтетические данные. Координатор запускает из rust/cli cargo test --release --locked --offline --test zai_messages_reasoning_continuation --test zai_messages_text --test zai_messages_tools --test zai_messages_usage_cache --test anthropic_messages_reasoning_continuation --test openai_chat_reasoning_continuation и python3 tests/test_zai_messages_product.py -v.
