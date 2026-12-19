# Реализация M5.03.r.openai-responses.usage-cache v1.0

6-003.openai-responses.usage-cache. Группа 74 после 72/73. Только rust/cli/src/** в rust/target/seq-refactor-worktree. Pin 0cb1d0f04e, packages/ai/test/provider/openai-responses.test.ts:2253–2336, packages/ai/src/protocols/open-responses.ts:915–935. Семь назначенных случаев и два общих. Сохранить границы M4, без новых API, Session state, cloud calls, credential auto-read или новых transport policies.

OU01. Для Responses не требуется явное capability true. OU02. allowedTools определяет tool_choice поверх none. Инструменты только объявляются. OU03. Вычесть чтение и запись кеша из input при расчёте nonCached. Сохранить исходные metadata, явные нули, serviceTier, cost до allowance. OU04. Неизменные function и три hosted cases 5/5/1/6, GPT-5.5 loop с явным 0. OU05. Повторить прежний reducer from_events_preserves_reasoning_order_and_finish_usage_precedence и stateless Responses. Не распространять изменения на другие протоколы без основания. Тесты пишет отдельный исполнитель, проверяет координатор. OU03 дополнительно проверить обе приложенные записи кеша на реальном HTTP без добавления записей в runtime.

## Публичный контракт M5.03.r.openai-responses.usage-cache v1.0

6-003.openai-responses.usage-cache, группа 74. Публичные opencode_rust::openai_responses::{prepare_request,generate} и opencode_rust::openai_chat::from_events с существующими сигнатурами. Все вызовы только на собственный loopback /v1/responses, Bearer test.

OU01. Базовый caller {"model":{"id":"gpt-4.1-mini","provider":"openai","route":{"id":"openai-responses"}},"prompt":"no cache","promptCacheKey":"request_cache"}. В .http.body и фактическом POST присутствует prompt_cache_key:"request_cache". При cache:"none" поле отсутствует. Отдельно model.capabilities:{promptCacheKey:false} исключает поле. Независимый исходный caller вновь передаёт ключ.

OU02. Caller gpt-5.2 того же provider/route, prompt "think", promptCacheKey:"session_123", generation:{presencePenalty:0.25,frequencyPenalty:-0.25}, toolChoice:"none".
Tools [{"name":"read","description":"Read a file","inputSchema":{"type":"object"}},{"name":"grep","description":"Search files","inputSchema":{"type":"object"}}].
providerOptions {"reasoningEffort":"high","reasoningSummary":"auto","include":["reasoning.encrypted_content"],"metadata":{"environment":"test","tenant":"acme"},"safetyIdentifier":"user_123","streamOptions":{"includeObfuscation":false},"topLogprobs":5,"truncation":"disabled","allowedTools":{"toolNames":["read","grep"],"mode":"required"},"maxToolCalls":4,"parallelToolCalls":false}.
В подготовке и реальном POST проверить отсутствие поля text и следующие поля
```json
{"store":false,"prompt_cache_key":"session_123","include":["reasoning.encrypted_content"],"reasoning":{"effort":"high","summary":"auto"},"metadata":{"environment":"test","tenant":"acme"},"safety_identifier":"user_123","stream_options":{"include_obfuscation":false},"top_logprobs":5,"presence_penalty":0.25,"frequency_penalty":-0.25,"truncation":"disabled","tool_choice":{"type":"allowed_tools","mode":"required","tools":[{"type":"function","name":"read"},{"type":"function","name":"grep"}]},"max_tool_calls":4,"parallel_tool_calls":false}
```

OU03. SSE added message msg_1, delta "Hello", delta "!", completed с id resp_1, service_tier default и usage {"input_tokens":5,"output_tokens":2,"total_tokens":7,"input_tokens_details":{"cached_tokens":1,"cache_write_tokens":2},"output_tokens_details":{"reasoning_tokens":0}}. Результат Hello! с input/output/nonCached/cacheRead/cacheWrite/reasoning/total 5/2/2/1/2/0/7, providerMetadata.openai точно равен raw. Сравнить usage ответа, step-finish, finish и reducer. Порядок step-start, text-start, две text-delta, text-end, step-finish, finish. Terminal metadata {openai:{responseId:"resp_1",serviceTier:"default"}}. Отдельно raw {input_tokens:5,output_tokens:2,cost:0,opencode:{allowance:0.0042}} даёт input/nonCached/output/total 5/5/2/7, cost:0, полное raw metadata и отсутствие cache/reasoning.

OU04–05. Повторить без правок Responses text/tools и общий тест usage-cache, включая function и три hosted tools, GPT-5.5 loop и shared reducer. Разрешены публичные тестовые драйверы rust/cli/tests/. Новый тест только rust/cli/tests/openai_responses_usage_cache.rs. Координатор запускает из rust/cli cargo test --release --locked --offline --test openai_responses_usage_cache --test openai_responses_text --test openai_responses_tools --test openai_chat_usage_cache и python3 tests/test_openai_responses_product.py -v.

OU03. Дополнительно разрешены дословные копии из specs/evidence/rust-m5/6-003.openai-responses.usage-cache/ в rust/cli/tests/fixtures/openai-responses/
- caches-the-system-prompt-on-gpt-6-2-sol.json SHA-256 eb063eb0e0c406673dd73f87bee692c6a4e0498a2dbf5472f3036026f425a7a6
- reports-cached-tokens-on-identical-second-call.json SHA-256 19ccc540e3c9cf82cba304ce987bb3576e5c1cc8dfce5ead8361839a5bc3a57e

Два реальных loopback запроса на запись с одинаковым caller из записанного system/user и параметров без расширения истории. Сравнить полные JSON body, тексты и usage ответа, step-finish, finish и from_events(result.events). Порядок чисел input/nonCached/cacheRead/cacheWrite/output/total/reasoning.
- GPT-6.2-sol Hi! — 4764/3/0/4761/6/4770/0 и 4764/3/4761/0/6/4770/0.
- GPT-4.1-mini Hi. — 4765/4765/0/0/3/4768/0 и 4765/157/4608/0/3/4768/0.

Все нули явные, полная raw usage с TTL в usage.providerMetadata.openai. Без облака и внешнего env.

OU03. В step-finish и finish поле event.providerMetadata равно {"openai":{"responseId":"resp_1","serviceTier":"default"}}. Отдельно event.usage.providerMetadata.openai содержит raw usage. Копирование terminal metadata в корень результата generate или reducer не требуется.
