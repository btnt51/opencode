# Публичный контракт M5.03.r.meta-responses.usage-cache v1.0

MU01. Без изменений повторить meta_responses_text, meta_responses_tools, openai_chat_usage_cache, включая sparse usage, чередование и приоритет terminal usage.

MU02. Публичные API openai_responses::{prepare_request,generate}, openai_chat::from_events. Базовый caller
```json
{"model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-responses"}},"prompt":"Hello","promptCacheKey":"meta-cache"}
```
Настоящий loopback POST /v1/responses, Bearer test. Проверить .http.body и фактический запрос. В базовом случае prompt_cache_key равен meta-cache. Независимо с cache:"none" и с model.capabilities:{promptCacheKey:false} поле отсутствует. Во всех случаях сохраняются store:false, include:["reasoning.encrypted_content"], stream:true.

MU03. Обычные added/delta/done для msg_1 с текстом Hello. В completed id:"resp_1" и raw usage
```json
{"input_tokens":5,"output_tokens":2,"total_tokens":7,"input_tokens_details":{"cached_tokens":1,"cache_write_tokens":2},"output_tokens_details":{"reasoning_tokens":0},"cost":0,"opencode":{"allowance":0.0042}}
```
Ожидаются input 5, nonCached 2, cacheRead 1, cacheWrite 2, output 2, reasoning явный 0, total 7, cost явный 0. В providerMetadata.meta весь raw объект. Одинаковая usage в generate, обоих terminal events и reducer. Terminal providerMetadata отдельно равна {meta:{responseId:"resp_1"}}.

MU04. При cache:"none" вернуть
```json
{"input_tokens":0,"output_tokens":0,"total_tokens":0,"input_tokens_details":{"cached_tokens":0,"cache_write_tokens":0},"output_tokens_details":{"reasoning_tokens":0}}
```
Все семь счётчиков токенов равны явному 0, cost отсутствует. При capability false вернуть {input_tokens:5,output_tokens:2,total_tokens:7}. Ожидаются input/nonCached/output/total 5/5/2/7, без cacheRead/cacheWrite/reasoning/cost. Raw metadata и Hello сохраняются.

MU05. Только синтетические данные и собственный loopback. Наблюдаемая usage не доказывает работу серверного кеша. Писать только rust/cli/tests/meta_responses_usage_cache.rs. Можно использовать публичную тестовую обвязку без изменения. Из product rust/cli координатор запустит
```sh
cargo test --release --locked --offline --test meta_responses_usage_cache --test meta_responses_text --test meta_responses_tools --test open_responses_usage_cache --test openai_responses_usage_cache --test openai_chat_usage_cache
python3 tests/test_meta_responses_product.py -v
```
