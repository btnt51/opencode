# Публичный контракт M5.03.r.minimax-chat.text v1.1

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
