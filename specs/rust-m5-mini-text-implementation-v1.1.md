# Реализация M5.03.r.minimax-chat.text v1.1

6-003.minimax-chat.text. Группа 47. Кандидат 1d168455f5 в rust/target/seq-refactor-worktree.

**MT01.** Основание 0cb1d0f04e, packages/ai/src/providers/minimax.ts и minimax/chat.ts, test/provider/minimax.test.ts и Chat-запись. Новый Original не нужен. Из четырёх ссылок две только K для других API. Composition относится к AnthropicMessages и OpenResponses, explicit auth/custom API bases только к Messages. У endpoints и thinking controls исполняются именно части Chat. Внешнее облако не проверять.

**MT02.** Использовать общий openai_chat::{generate,stream,from_events}, selector model.route.id minimax-chat, namespace minimax. Добавить thinking из providerOptions если присутствует и reasoning_split=reasoningSplit ?? true. max_completion_tokens по Chat. Не синтезировать strict. thinking объект с type String без выдуманного enum. reasoningSplit Boolean. Проверять типы до сети. Сохранить defaults model.options, приоритеты caller, headers и HTTP overlays.

**MT03.** Сначала точный replay исходного EOF без [DONE]. Затем добавить синтетический sentinel и проверить эквивалентность. Tool loop вне группы.

**MT04.** Только @opencode/ai/providers/minimax/chat на прежний нативный stateless путь. Root @opencode/ai/providers/minimax соответствует Messages. Не добавлять чтение MINIMAX_API_KEY из окружения и обход прежнего explicit opt-in. Не расширять M4, redirects, публичный CLI или генерацию через Bun.

**MT05.** Production только rust/cli/src/**. Тесты пишет отдельный исполнитель. Проверки приложения и прежние M4 credentials, redirects и маршруты продукта координируются отдельно.

## Публичный контракт M5.03.r.minimax-chat.text v1.1

6-003.minimax-chat.text. Только новые rust/cli/tests/minimax_chat_text.rs, rust/cli/tests/test_minimax_chat_product.py и записи под rust/cli/tests/fixtures/minimax-chat/.

**MT01.** Проверять MiniMax Chat. Базовый пакет MiniMax соответствует Messages. Его композиция и профиль аутентификации не проверяются этим набором. Прежние профили оставить без изменений.

**MT02.** Публичные openai_chat API. model.route.id="minimax-chat", provider minimax. При providerOptions {thinking:{type:"disabled"},reasoningSplit:false} и maxTokens 128 ожидать thinking disabled, reasoning_split false, max_completion_tokens 128, stream usage enabled, отсутствие store. По умолчанию reasoning_split true и без thinking. Неверные reasoningSplit "false" и нестроковый thinking.type → InvalidRequest до сети. Явный api_key даёт Bearer. При api_key=None заданный caller.headers x-api-key сохраняется без Bearer. Использовать лишь синтетические значения.

**MT03.** Дословно скопировать specs/evidence/rust-m5/6-003.minimax-chat.text/m3-streams-text-with-thinking-disabled.json SHA-256 93600140630bb255bd4d8f2c05a6ea9234fc56cd6e09c782d784aede535faece.

    {"model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},"prompt":"What is 173 multiplied by 219? Reply with only the final integer.","generation":{"maxTokens":1536},"providerOptions":{"thinking":{"type":"disabled"}}}

Свой base URL /v1. Сравнить полный POST /v1/chat/completions body с записью. Вернуть исходный SSE и чистый EOF. В записи нет [DONE]. Ожидать текст 37887, stop/raw stop, usage input179/output3/total182/nonCached51/cacheRead128. Нет cacheWrite и reasoningTokens. Полный raw usage под minimax. В from_events нет reasoning parts и поля reasoning. Нет tools:null и автоматического запроса. Для второго независимого вызова добавить к телу data: [DONE]\n\n. Полный результат совпадает с первым.

**MT04.** Прежний serve, tui-compat on, logical, model-route openai-chat, tool-policy none, max-steps 4, instructions v2 и пустой каталог. ROOT без providers. Внешний CONFIG provider fixture-minimax, точный package @opencode/ai/providers/minimax/chat, settings apiKey=public/baseURL=свой /v1/thinking disabled и alias.modelID=MiniMax-M3. Basic-auth POST /api/experimental/generate/text с prompt и model {providerID:"fixture-minimax",id:"alias"}. Два уникальных ответа {data:{text:ANSWER}}. Проверить headers, неизменность Session/history/inbox и ноль обращений к другому origin.

**MT05.** Из rust/cli без env и Bun для Cargo. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Ready 70 с, HTTP и close 10 с, exit 0, EOF и исчезновение профиля bridge.

    cargo test --release --locked --offline --test minimax_chat_text --test alibaba_chat_text --test openai_chat_reasoning_continuation --test openai_chat_usage_cache
    python3 tests/test_minimax_chat_product.py -v
