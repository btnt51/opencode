# Реализация M5.03.r.groq-chat.reasoning-continuation v1.0

6-003.groq-chat.reasoning-continuation. Группа 31. Кандидат d35e7ec454.

**GR01.** Четыре Groq и два общих сценария. Для продолжения выделен конкретный сценарий повтора. Исторических выбранных примеров нет. Внешнее облако не оценивается.

**GR02.** Дополнить отдельной записью Qwen parsed на настоящем HTTP/SSE с ранее выбранным маршрутом. Проверить тело, текст, рассуждение и счётчики целиком.

**GR03.** Повторить проверки идентичности, GPT-OSS defaults/exclusion и передачи его ответа, parsed по умолчанию и два общих сценария свёртки. Без автоматического продолжения.

**GR04.** Провести проверки приложения с сохранением M4, ограничений и очистки. В продукте без изменений. Новый запуск Original не нужен.

## Публичный контракт M5.03.r.groq-chat.reasoning-continuation v1.0

6-003.groq-chat.reasoning-continuation.

**GR01.** Повторить Groq text/tools и OpenAI reasoning без изменений.

**GR02.** Разрешена дословная копия specs/evidence/rust-m5/6-003.groq-chat.reasoning-continuation/streams-qwen-parsed-reasoning.json SHA-256 7e4a17b28b69f9ade9c22944d0f367ec974c624226dc647cda43e03f54d47132. Публичный generate

```json
{"model":{"id":"qwen/qwen3.6-27b","provider":"groq","route":{"id":"groq-chat"}},"prompt":"What is 173 multiplied by 219? Think through the arithmetic, then reply with only the final integer.","generation":{"maxTokens":2048},"providerOptions":{"reasoningEffort":"default"}}
```

Свой /openai/v1/chat/completions, сравнить полный body с записью и вернуть её SSE bytes. Ожидать текст 37887, stop/raw stop, usage 36/479/515, reasoningTokens 471. Полное from_events(result.events).reasoning равно объединению записанных delta.reasoning строк с Unicode, пробелами и LF. Metadata namespace groq. Ровно один запрос.

**GR03.** Сохранить общие и GPT-OSS профили. Cargo без env, Bun и внешней сети.

**GR04.** Только новые rust/cli/tests/groq_chat_reasoning_continuation.rs и его запись под rust/cli/tests/fixtures/groq-chat/. Сохранить сроки, сокрытие секретов и очистку. Из rust/cli

```text
cargo test --release --locked --offline --test groq_chat_reasoning_continuation --test groq_chat_text --test groq_chat_tools --test openai_chat_reasoning_continuation
python3 tests/test_groq_chat_product.py -v
```
