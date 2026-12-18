# Реализация M5.03.r.groq-chat.tools v1.0

6-003.groq-chat.tools. Группа 33. Кандидат 3b9e1977f7.

**GK01.** Восемь назначенных сценариев провайдеров и два общих. В исторических ячейках нет выбранных примеров. Проверить записи и источники 0cb1d0f04e по ec718a9f, без нового запуска Original.

**GK02–GK03.** Сохранить публичные openai_chat::{generate,stream,from_events}, настройки Groq и отдельные явные вызовы с настоящим HTTP/SSE. Восстановить историю из ответа с фактическими идентификаторами. Результаты предоставляет вызывающая сторона. Без нового API и внутреннего цикла.

**GK04.** Повторить без изменений Groq text для приоритета настроек и parallel, Alibaba text и tools для сборки вызова, пустых фрагментов, завершённого вызова, изображений и области применения ограничения ID. Не переносить ограничение 40 знаков на все модели Groq.

**GK05.** Изменений продукта не планируется. Только новые проверки в путях приложения к заданию. При выявлении сбоя согласовать корректировку задания с аналитиком. Сохранить M4, ограничения, сокрытие секретов и завершение.

## Публичный контракт M5.03.r.groq-chat.tools v1.0

6-003.groq-chat.tools. Новые rust/cli/tests/groq_chat_tools.rs и записи в rust/cli/tests/fixtures/groq-chat/. Существующие тесты не менять.

**GK01.** Разрешено дословно копировать из specs/evidence/rust-m5/6-003.groq-chat.tools/

- continues-qwen-parallel-tool-calls.json SHA-256 4349317301012ac24f8558cea9c0ed669b370ba5a09d8d910e719d12a6846b3d
- replays-gpt-oss-reasoning-through-a-tool-loop.json SHA-256 d6a9ce6798f1ba0a45bdccfc4da3c1ac872be5aaccf28528ea95a04459c5ba28

**GK02.** Публичные generate/from_events, model.provider groq, route.id groq-chat. Собственный HTTP/SSE на /openai/v1. Для llama-3.3-70b-versatile, prompt Hello, function tool и generation.maxTokens 64 без providerOptions проверить max_completion_tokens 64, reasoning_format parsed, stream_options.include_usage true, отсутствие store/max_tokens/include_reasoning/parallel_tool_calls/service_tier/user и отсутствие strict у функции.

**GK03.** qwen/qwen3.6-27b, maxTokens 1536, providerOptions {reasoningEffort:"none",parallelToolCalls:true}. Два явных generate с toolChoice {type:"required"} затем {type:"none"}. Взять первый user и tools из записи. В обоих replay полное сравнение каждого POST body с записью, ровно один запрос за generate. Вторая история строится из фактического assistant через from_events и результатов по фактическим ID.

```json
{"role":"tool","content":[{"type":"tool-result","id":"ACTUAL_ID","name":"lookup_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]}
```

Два вызова lookup_weather по порядку ymftvsqar для {"city":"Paris"}, 968mxnfem для {"city":"London"}. Нет cache hints. Первый reason tool-calls/raw tool_calls и usage 326/54/380. Затем stop/raw stop без вызовов, полный текст по записи и usage 426/34/460.

**GK04.** openai/gpt-oss-20b, maxTokens 1536, {reasoningEffort:"low",includeReasoning:true}, required → none. Вызов fc_db90d537-d954-4c54-86ed-0fe04424fbb3, lookup_weather/Paris. Полное reasoning из from_events соответствует записи. Во втором теле оно в reasoning, без reasoning_content и reasoning_format. Счётчики 169/37/206 с reasoningTokens 14, затем 224/15/239 без reasoningTokens. В конце точно «Paris is sunny with a temperature of 18°C.» без вызова. Внешняя функция не запускается.

**GK05.** Из rust/cli без env и Bun для Cargo. Запуски координируются отдельно.

```text
cargo test --release --locked --offline --test groq_chat_tools --test groq_chat_text --test alibaba_chat_text --test alibaba_chat_tools
python3 tests/test_groq_chat_product.py -v
```
