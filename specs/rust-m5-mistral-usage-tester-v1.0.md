# Публичный контракт M5.03.r.mistral-chat.usage-cache v1.0
Публичные opencode_rust::mistral_chat::generate(base_url: &str, api_key: Option<&str>, caller: &serde_json::Value, timeout: Duration) и opencode_rust::openai_chat::from_events(events: &[Value]) возвращают Result<Value, Error>.

MU01. Повторить без изменений проверки Mistral text/tools, включая 1-lowering, 2-prefix, 2-dropped, 2-none, 2-unsupported, 2-long и 2-conflict. Native key перекрывает общий, cache none и capability false исключают ключ, длинный ключ сохраняется.

MU02. Caller {"model":{"id":"mistral-large-latest"},"prompt":"Hello"}. Собственный loopback HTTP 200 SSE {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":RAW}, далее [DONE]. Три RAW литерала с ожидаемыми cacheReadInputTokens / nonCachedInputTokens

- {"prompt_tokens":5,"completion_tokens":2,"total_tokens":7,"num_cached_tokens":9} → 5/0
- {"prompt_tokens":5,"completion_tokens":2,"prompt_token_details":{"cached_tokens":2}} → 2/3
- {"prompt_tokens":5,"completion_tokens":2,"prompt_tokens_details":{"cached_tokens":3}} → 3/2

Везде .usage.inputTokens 5, outputTokens 2, totalTokens 7. providerMetadata.mistral равен RAW целиком. reasoningTokens и cacheWriteInputTokens отсутствуют. Те же значения у from_events(result.events).usage.

MU03. Повторить неизменённый from_events_preserves_reasoning_order_and_finish_usage_precedence.
MU04. Повторить неизменённую запись text/usage с [DONE] и чистым EOF и продуктовый тест.
MU05. Новый файл только rust/cli/tests/mistral_chat_usage_cache.rs. Обычный Cargo test без внешних env и Bun. HTTP только loopback. Никаких внешних моделей и исполнения инструментов. Из rust/cli cargo test --release --locked --offline --test mistral_chat_usage_cache --test mistral_chat_text --test mistral_chat_tools --test openai_chat_usage_cache и python3 tests/test_mistral_chat_product.py -v.
