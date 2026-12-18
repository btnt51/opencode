# Реализация M5.03.r.groq-chat.text v1.0

Псевдоним 6-003.groq-chat.text. Кандидат ac71d6b970 в rust/target/seq-refactor-worktree.

**GT01. Основание.** Группа 32. Четыре сценария запроса Groq и общие AT/UC/RN. Источник релиза 0cb1d0f04e в packages/ai/src/providers/groq.ts. Наблюдения ec718a9f в passingTitles/720 и 724–729. Исторический ответ и EOF наследуются, нет выбранных примеров. Нового Original не нужно.

**GT02. Общий адаптер.** Сохранить публичные generate, stream, from_events и classify_failure. Выбирать Groq по model.route.id, независимо от hostname и model.provider. По умолчанию namespace groq, max_completion_tokens, reasoningField=reasoning, requireReasoning=false, strict=false. Для префикса openai/gpt-oss- без reasoning_format, явный Boolean include_reasoning. Для прочих reasoning_format=parsed, без include_reasoning.

**GT03. Параметры.** Поддержать model.options.providerOptions/headers/http и соответствующие поля caller. Приоритет полей запроса по ключам. Применить ожидания приложения. Проверять типы includeReasoning и user до сети. Не ограничивать reasoningEffort и serviceTier выдуманным набором значений.

**GT04. Продукт.** Только точный @opencode/ai/providers/groq на Rust stateless text path с сохранением прежних Session и других маршрутов. Не направлять Groq через Bun. Сохранить headers, запрет redirects, M4, ограничения и очистку ошибок.

**GT05. Поставка.** Только rust/cli/src/**. Тесты пишет отдельный исполнитель. Проверки проводит координатор. Обязательны также прежние продуктовые сценарии.

## Публичный контракт M5.03.r.groq-chat.text v1.0

Псевдоним 6-003.groq-chat.text. Запись только в новые rust/cli/tests/groq_chat_text.rs, rust/cli/tests/test_groq_chat_product.py и fixtures под rust/cli/tests/fixtures/groq-chat/.

**GT01. Запись и API.** Разрешена дословная копия specs/evidence/rust-m5/6-003.groq-chat.text/streams-text-with-usage.json SHA-256 891a4e65893d3a38cab04bdfc912d9c0b6f80a6110bfa2fa9a574222bd1d0531. Использовать прежние публичные opencode_rust::openai_chat API и собственный HTTP listener. Cargo без внешнего env, Bun и сети. Выбор обёртки по model.route.id="groq-chat", работает и с пользовательским provider.

**GT02. Полный replay.**

```json
{"model":{"id":"openai/gpt-oss-20b","provider":"groq","route":{"id":"groq-chat"}},"prompt":"Reply with exactly one word: hello","generation":{"maxTokens":512},"providerOptions":{"reasoningEffort":"low","includeReasoning":false,"serviceTier":"on_demand","user":"recorded-test"}}
```

Собственный base URL /openai/v1. Сравнить POST /openai/v1/chat/completions и полный body с разобранным request.body записи. Вернуть оригинальные status/content-type/body. Ожидать hello, stop/raw stop, usage input78/output20/total98/nonCached78/reasoning10, весь raw usage под /usage/providerMetadata/groq, отсутствуют cacheRead/cacheWrite. В from_events нет reasoning parts. Удалить только [DONE] и повторить с чистым EOF, полный результат совпадает.

**GT03. Четыре случая и проверки входа.**

1. model.id="qwen/qwen3.6-27b", provider="custom-groq", route.id="groq-chat". Задать model.options

```json
{"providerOptions":{"reasoningEffort":"default","parallelToolCalls":true,"serviceTier":"flex","user":"test-user"},"headers":{"x-client":"test"},"http":{"body":{"custom":"value"}}}
```

В корне caller.providerOptions={parallelToolCalls:false,includeReasoning:false}. Объявить function tool. Проверить reasoning_effort=default, reasoning_format=parsed, parallel_tool_calls=false, service_tier=flex, user=test-user, custom=value, x-client=test. Отсутствуют include_reasoning и camelCase option keys.
2. GPT-OSS с tools и caller.toolChoice={type:"auto",disableParallelToolUse:true} → parallel_tool_calls=false. Без tools и при parallelToolCalls=true поле отсутствует.
3. GPT-OSS messages по порядку user Think, normalized assistant с reasoning Thinking и text Answer, user Again, assistant content "Answer only", user Continue. Options reasoningEffort=low/includeReasoning=false. Первый assistant содержит reasoning=Thinking/content=Answer, без reasoning_content. У второго нет reasoning. Проверить reasoning_effort=low, include_reasoning=false, отсутствие reasoning_format.
4. Для openai/gpt-oss-20b, openai/gpt-oss-120b и openai/gpt-oss-safeguard-20b по умолчанию нет reasoning_format/include_reasoning.

Некорректный includeReasoning="false" либо нестроковый user → reason InvalidRequest до сети. Без tools не появляется tools:null. strict автоматически не добавляется.

**GT04. Продукт.** Прежний serve профиль tui-compat on, logical, model-route openai-chat, tool-policy none, max-steps 4, instructions v2 и пустой каталог. Внешний CONFIG provider fixture-groq, package @opencode/ai/providers/groq, settings apiKey=public/baseURL=loopback /openai/v1/includeReasoning=false, alias.modelID=openai/gpt-oss-20b, output limit 256. ROOT без providers. Настроить собственный заголовок модели. Basic-auth POST /api/experimental/generate/text с prompt и model {providerID:"fixture-groq",id:"alias"}. Два разных ответа {data:{text:ANSWER}}. Проверить wire model, параметры Groq, заголовок, неизменность Session/history/inbox. Другой origin не получает заголовков и запросов.

**GT05. Команды из rust/cli.** Не менять прежние тесты. Ready 70 с, HTTP 10 с, close 10 с, exit0, EOF и исчезновение bridge-профиля. Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без дополнительного PYTHONPATH.

```text
cargo test --release --locked --offline --test groq_chat_text --test alibaba_chat_text --test openai_chat_usage_cache --test openai_chat_reasoning_continuation
python3 tests/test_groq_chat_product.py -v
```
