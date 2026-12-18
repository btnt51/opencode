# Публичный контракт M5.03.r.alibaba-chat.text v1.0

Псевдоним 6-003.alibaba-chat.text. Запись только в новые rust/cli/tests/alibaba_chat_text.rs, rust/cli/tests/test_alibaba_chat_product.py, rust/cli/tests/fixtures/alibaba-chat/.

**AT01. Эталон.** Разрешено дословно копировать из specs/evidence/rust-m5/6-003.alibaba-chat.text/

- qwen-disabled.json SHA-256 e3e59db8b87b53fe908c2ae34771f167c5ed4f0ad74fda67de0ff5503fe0ff24
- cases.json SHA-256 c4565ebe36b40b4b0b1b51e586f552451a0095d969d70270d58fac87df0d9976

Обычный Cargo test использует локальные копии, без env/Bun/внешней сети.

**AT02. Прежние opencode_rust::openai_chat::{generate,stream,from_events,classify_failure}.** Caller Alibaba

```json
{"model":{"id":"qwen3.7-plus","provider":"alibaba","route":{"id":"alibaba-chat"}},"messages":[{"role":"user","content":[{"type":"text","text":"What is 173 multiplied by 219? Reply with only the final integer.","cache":{}}]}],"generation":{"maxTokens":4096},"providerOptions":{"enableThinking":false}}
```

Свой /compatible-mode/v1/chat/completions сравнивает полный body с разобранным request.body записи. Вернуть записанные status/content-type/body. Ожидать 37887, reason {normalized:"stop",raw:"stop"}, usage input32/output5/total37/nonCached32/cacheRead0/cacheWrite0, raw usage под alibaba. Без reasoning parts. При повторе удалить только SSE [DONE], корректный EOF даёт тот же полный результат.

**AT03. Общие проверки OpenAI Chat без Alibaba selector.**

- Полностью сравнить wire messages для трёх cases.messages[].caller с expectedMessages без cache_control.
- Streamed lookup call_1, arguments фрагменты `{"query"` и `:"weather"}` → tool-input-delta.input {} и {query:"weather"}, затем один завершённый вызов с тем же ID.
- Filtered lookup с незаконченным `{"query":"weather"` и finish content_filter → partial input {query:"weather"}, причина content-filter, нет tool-input-end/tool-call. Отдельно missing name + content_filter также успешно завершается без исполняемого вызова.
- http.body.metadata={source:"test"}, http.query.debug="1", x-custom=yes, конфликтующий Authorization и api_key=fresh-key → query сохранён, metadata добавлена, stream=true, stream_options.include_usage=true, единственный Bearer fresh-key.
- Прежние тесты RN/UC повторяют signature-only, Kimi summary, declared reasoning field и malformed cost.
- Каждая строка overflow через classify_failure с status400 → reason InvalidRequest, classification:Option<String> со значением context-overflow. Для каждой policy с её status и сериализованным body → reason ContentPolicy.
- При includeRaw=true stream выдаёт {type:"raw",data:FRAME} до событий каждого JSON frame. Без флага raw отсутствует, остальные события те же. Generate с флагом и без него полностью равны. Использовать допустимые OpenAI Chat frames, включая игнорируемый JSON frame.

**AT04. Продукт.** Прежний serve CT04, logical, model-route openai-chat, tool-policy none, max-steps 4, instructions v2 и пустой каталог, tui-compat on. Внешний CONFIG, ROOT без providers

```json
{"providers":{"fixture-alibaba":{"package":"@opencode/ai/providers/alibaba/chat","settings":{"apiKey":"public","baseURL":"LOOPBACK/compatible-mode/v1","enableThinking":false},"models":{"alias":{"modelID":"wire-alibaba","limit":{"context":65536,"output":256}}}}}}
```

Basic auth, POST /api/experimental/generate/text с {prompt:"UNIQUE",model:{providerID:"fixture-alibaba",id:"alias"}}. Приёмник получает wire-alibaba, enable_thinking=false и max_completion_tokens. Ответ {data:{text:ANSWER}}. Повторить с другими значениями. Session/history/inbox сохраняются.

**AT05. Проверки.** Из rust/cli cargo test --test alibaba_chat_text и python3 tests/test_alibaba_chat_product.py -v без PYTHONPATH. Прежние тесты не изменять. Сроки ready 70 с, HTTP 10 с, close 10 с. Exit 0, EOF и исчезновение bridge-профиля до внешней уборки.

## Приложение AT02

Проверить providerOptions → тело Alibaba

```text
reasoningEffort → reasoning_effort
enableThinking → enable_thinking Boolean
thinkingBudget → thinking_budget Int
preserveThinking → preserve_thinking Boolean
clearThinking → clear_thinking Boolean
thinking → thinking {type:String}
toolStream → tool_stream Boolean
parallelToolCalls → parallel_tool_calls Boolean
repetitionPenalty → repetition_penalty Number
responseFormat → response_format {type:String,json_schema?:Object}
enableSearch → enable_search Boolean
searchOptions → search_options {forced_search?:Boolean,search_strategy?:String,enable_search_extension?:Boolean}
generation.topK → top_k Int (generation на уровне caller)
```

Не запрещать неизвестную строку стратегии. При отсутствии parallelToolCalls допустима инверсия toolChoice.disableParallelToolUse. Отсутствующие значения не синтезировать. При maxTokens=32000 и thinkingBudget=131071 ожидается 16000, без maxTokens — 131071. preserveThinking:"false" → InvalidRequest до сети. Маркер cache_control:{type:"ephemeral"} в Qwen обусловлен явным cache:{} на text part.

**Уточнение AT03.** Флаг includeRaw находится в корне caller рядом с model и prompt. Значение data в raw равно полному декодированному JSON frame, включая игнорируемый JSON. SSE-комментарии, разделители и служебный [DONE] не порождают raw-событий.

**Порядок AT03.** Обычный lookup даёт step-start → tool-input-start → tool-input-delta → tool-input-delta → tool-input-end → tool-call → step-finish → finish. Во всех tool-событиях поля id="call_1", name="lookup". При content_filter с именем ожидаются step-start → tool-input-start → tool-input-delta с input {query:"weather"} → step-finish → finish. Для варианта без имени утверждаются успешный content-filter и отсутствие завершённого вызова. Заголовки передаются в корне caller.headers, http содержит body и query.

**Уточнение AT02/AT03.** При отсутствии tools в caller Qwen ключ отсутствует в полном теле запроса. Для метаданных выбирается model.route.providerMetadataKey, иначе model.provider, иначе openai. В дополнительном случае с provider moonshot подпись sig-only сохраняется в providerMetadata.moonshot.reasoningDetails. Поле format не задаёт пространство метаданных. Этот дополнительный пример не заменяет проверку поздней подписи RN.
