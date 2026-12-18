# Реализация M5.03.r.moonshot-chat.text v1.0

6-003.moonshot-chat.text. Группа 57. Кандидат 29ea70aa1e в rust/target/seq-refactor-worktree.

**MS01.** Основание 0cb1d0f04e, packages/ai/src/providers/moonshot.ts и moonshot/chat.ts, test/provider/moonshot.test.ts. Composition/endpoints и reasoning-options только в части Chat. Сценарий подписей Messages остаётся K у AnthropicMessages, fallback credentials и overlays у OpenResponses. Исторических выбранных примеров нет. Новый Original не нужен.

**MS02.** Публичные openai_chat API. Selector model.route.id moonshot-chat. Provider moonshotai, namespace moonshot. Defaults max_tokens, reasoning_content, strict false и promptCacheKey capability true. Девять записей, у default K3 также чистый EOF.

**MS03.** reasoningEffort String → reasoning_effort. thinking с type String и опциональным keep String или null. Ошибка keep до сети. Не синтезировать options по модели. Сохранить defaults, приоритеты caller, explicit auth и overlays. Без нового auto-read MOONSHOT_API_KEY и MOONSHOTAI_API_KEY.

**MS04.** Подключить оба точных пакета Moonshot из приложения через native stateless. Сохранить M4, обработку полномочий, redirects, Session и прочие API.

**MS05.** Production только rust/cli/src/**. Тесты пишет отдельный исполнитель. Проверки приложения и прежние регрессии выполняет координатор.

## Публичный контракт M5.03.r.moonshot-chat.text v1.0

6-003.moonshot-chat.text. Только новые rust/cli/tests/moonshot_chat_text.rs, rust/cli/tests/test_moonshot_chat_product.py и записи под rust/cli/tests/fixtures/moonshot-chat/.

**MS01.** Разрешены дословные копии девяти *streams-text*.json из specs/evidence/rust-m5/6-003.moonshot-chat.text/. Прежние публичные generate/from_events, свой /v1/chat/completions, Cargo без внешней сети и Bun.

**MS02.** Параметризованный replay. Model {id:RECORDED_MODEL,provider:"moonshotai",route:{id:"moonshot-chat"}}, generation.maxTokens 4096. Prompt из записи. Явные reasoning_effort/thinking из request body передать в camelCase providerOptions. Отсутствующие не задавать.

| Запись | input/output/total | reasoningTokens |
|---|---:|---:|
| k3 default-effort |101/162/263|147|
| k3 high-effort |102/74/176|59|
| k3 low-effort |102/71/173|56|
| k3 max-effort |101/183/284|168|
| kimi-k2-6 default-thinking |23/255/278|251|
| kimi-k2-6 disabled-thinking |23/5/28|1|
| kimi-k2-6 enabled-thinking |23/277/300|273|
| kimi-k2-7-code-highspeed default-thinking |23/88/111|84|
| kimi-k2-7-code default-thinking |23/184/207|180|

Сравнить полный body, вернуть исходный SSE. Текст 37887, stop/raw stop. Полное reasoning через from_events равно объединению записанных scalar reasoning_content. У disabled-thinking нет reasoning при reasoningTokens 1. Полный raw usage под moonshot. CacheRead 101 у K3 max, 23 у K2.6 enabled, nonCached в обоих 0. В остальных nonCached=input, cacheRead отсутствует. Без cacheWrite везде. Default K3 повторить без [DONE] с равенством результатов.

**MS03.** На собственном endpoint для kimi-k2.6, kimi-k2.7-code, kimi-k2.7-code-highspeed, kimi-k3, future-model с maxTokens 100 ожидать max_tokens 100, без options нет thinking/reasoning_effort/store/max_completion_tokens. Проверить thinking {type:"disabled"}, {type:"enabled",keep:"all"}, {type:"enabled",keep:null}, произвольный будущий строковый type. Effort low/high/max/future-effort сохраняется. keep 42 → InvalidRequest до сети. Явный x-api-key при api_key=None сохраняется без Authorization.

**MS04.** Прежний serve logical, tui-compat on, model-route openai-chat, tool-policy none, max-steps 4, instructions v2 и пустой каталог. ROOT без providers. Внешний CONFIG, свой baseURL, apiKey=public, alias.modelID=kimi-k3. Проверить отдельно @opencode/ai/providers/moonshot и @opencode/ai/providers/moonshot/chat через POST /api/experimental/generate/text. Два уникальных ответа, wire max_tokens, отсутствие незаданных thinking/effort, configured headers. Session/history/inbox неизменны, другой origin не получает запросов и ключей.

**MS05.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Ready 70 с, HTTP и close 10 с, exit 0, EOF и исчезновение профиля bridge. Другие API не добавлять.

    cargo test --release --locked --offline --test moonshot_chat_text --test alibaba_chat_text --test openai_chat_reasoning_continuation --test openai_chat_usage_cache
    python3 tests/test_moonshot_chat_product.py -v
