# Реализация M5.03.r.open-responses.usage-cache v1.0

Группа 64, база 1394a8114f, pin 0cb1d0f04e. Для кеша контракт задан кодом, для usage назначены 1586/1591. Не переносить наблюдения OpenAI и xAI.
NU01. Повторить text/tools и openai_chat_usage_cache::from_events_preserves_reasoning_order_and_finish_usage_precedence.
NU02–04. Через HTTP проверить ключ кеша по умолчанию и оба отключения, вложенные счётчики, нули, пропуски и полные метаданные.
NU05. Сохранить NT/NK, OpenAI Responses usage, M4, ограничения и обработку секретов. Без новых наблюдений Original, облачного кеша, TTL, WS или других размещений. Только тесты. Изменения production не разрешены, о публичных несоответствиях сообщить координатору.

## Публичный контракт M5.03.r.open-responses.usage-cache v1.0

NU01. Без изменений повторить open_responses_text, open_responses_tools, openai_chat_usage_cache, включая sparse usage, чередование и приоритет terminal usage.

NU02. Публичные API openai_responses::{prepare_request,generate}, openai_chat::from_events. Базовый caller
```json
{"model":{"id":"fixture-model","provider":"neutral-fixture","route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}},"prompt":"Hello","promptCacheKey":"neutral-cache"}
```
Настоящий loopback POST /v1/responses, Bearer test. Проверить .http.body и фактический запрос. В базовом случае prompt_cache_key равен neutral-cache. Независимо с cache:"none" и с model.capabilities:{promptCacheKey:false} поле отсутствует. Остальные поля соответствуют прежнему baseline.

NU03. Обычные added/delta/done для msg_1 с текстом Hello. В completed id:"resp_1" и raw usage
```json
{"input_tokens":5,"output_tokens":2,"total_tokens":7,"input_tokens_details":{"cached_tokens":1,"cache_write_tokens":2},"output_tokens_details":{"reasoning_tokens":0},"cost":0,"opencode":{"allowance":0.0042}}
```
Ожидаются input 5, nonCached 2, cacheRead 1, cacheWrite 2, output 2, reasoning явный 0, total 7, cost явный 0. В providerMetadata.openresponses весь raw объект. Одинаковая usage в generate, обоих terminal events и reducer. Terminal providerMetadata отдельно равна {openresponses:{responseId:"resp_1"}}.

NU04. При cache:"none" вернуть
```json
{"input_tokens":0,"output_tokens":0,"total_tokens":0,"input_tokens_details":{"cached_tokens":0,"cache_write_tokens":0},"output_tokens_details":{"reasoning_tokens":0}}
```
Все семь счётчиков токенов равны явному 0, cost отсутствует. При capability false вернуть {input_tokens:5,output_tokens:2,total_tokens:7}. Ожидаются input/nonCached/output/total 5/5/2/7, без cacheRead/cacheWrite/reasoning/cost. Raw metadata и Hello сохраняются.

NU05. Только синтетические данные и собственный loopback. Наблюдаемая usage не доказывает работу серверного кеша. Писать только rust/cli/tests/open_responses_usage_cache.rs. Можно использовать публичную тестовую обвязку без изменения. Из product rust/cli координатор запустит
```sh
cargo test --release --locked --offline --test open_responses_usage_cache --test open_responses_text --test open_responses_tools --test openai_responses_usage_cache --test openai_chat_usage_cache
python3 tests/test_open_responses_product.py -v
```
