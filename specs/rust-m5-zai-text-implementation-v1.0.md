# Реализация M5.03.r.zai-chat.text v1.0

6-003.zai-chat.text. Группа 87. Кандидат c93e58571e в rust/target/seq-refactor-worktree.

**ZT01.** Десять случаев Chat и четыре общих. Сохранить исходные профили. Исторических выбранных примеров нет. К 0cb1d0f04e по packages/ai/src/protocols/zai-chat.ts, providers/zai.ts, providers/zai-coding-plan.ts и Chat exports. Новый запуск Original не нужен.

**ZT02.** Общий openai_chat API, без дублирования decoder. Selectors zai-chat и zai-coding-chat, provider IDs zai и zai-coding-plan, namespace обоих zai. Defaults max_tokens, reasoning_content, strict false, zaiToolStream false. Декодер по имени модели не выбирать. Исходные ответы с [DONE]. Отдельно проверить EOF.

**ZT03.** reasoningEffort, thinking {type?:String,clear_thinking?:Boolean}, toolStream, doSample, responseFormat {type:String}, requestID/userID по публичным отображениям. Сохранить явные false, произвольные строковые значения, defaults и приоритеты caller. Автоматический tool_stream только при tools и поддерживаемом GLM с 4.6 по точному предикату pin, явный параметр приоритетен. Effort none не означает отключение thinking.

**ZT04.** Четыре точных пакета приложения подключить к Rust stateless, исключить Coding Messages/Responses и Images. Сохранить M4, полномочия, заголовки, отказ от redirects и Session. Без автозагрузки ZAI_API_KEY.

**ZT05.** Production только rust/cli/src/**. Тесты пишет отдельный исполнитель. Проверки приложения и прежние регрессии выполняет координатор.

## Публичный контракт M5.03.r.zai-chat.text v1.0

6-003.zai-chat.text. Только новые rust/cli/tests/zai_chat_text.rs, rust/cli/tests/test_zai_chat_product.py и записи под rust/cli/tests/fixtures/zai-chat/.

**ZT01.** Разрешены дословные копии 15 *-streams-*.json из specs/evidence/rust-m5/6-003.zai-chat.text/. Прежние публичные generate/from_events, свой HTTP listener, без внешнего env или Bun в Cargo.

**ZT02.** Параметризованный replay. model.route.id zai-chat, provider zai, namespace zai. ID и prompt из записи. generation.maxTokens 4096. В providerOptions передавать только явные reasoning_effort как reasoningEffort и thinking. Для GLM 4.7 проверить thinking disabled/enabled, для 5.2 оба thinking и none/minimal/low/medium/high/xhigh/max, для 5.3 default/low/high/max.

Сравнить каждый POST body целиком. Вернуть исходный SSE вместе с [DONE]. Текст 37887, stop/raw stop. Полное reasoning через from_events равно объединению записанных reasoning_content. В обеих записях thinking disabled нет reasoning, у GLM 5.2 effort none оно есть. Usage input/output/total по raw prompt_tokens/completion_tokens/total_tokens. reasoningTokens по completion_tokens_details.reasoning_tokens либо отсутствует. Output не увеличивать повторно. Во всех 15 cacheRead 0, nonCached=input, cacheWrite отсутствует. Полный raw usage под zai. Только default GLM 5.3 повторить без маркера конца с чистым EOF и полным равенством результатов.

**ZT03.** Проверить явные false, thinking без type, clear_thinking Boolean, будущие строки type/effort/responseFormat.type. doSample→do_sample, requestID/userID→request_id/user_id, responseFormat→response_format. clear_thinking="false" или requestID=42 → InvalidRequest до сети. С function tool у GLM 4.5 нет автоматического tool_stream, у 4.6/4.7/5.3 true, явный toolStream false сохраняется. Без tools автоматического tool_stream нет. Без исполнения инструмента.

**ZT04.** Прежний serve logical, tui-compat on, model-route openai-chat, tool-policy none, max-steps 4, instructions v2 и пустой каталог. ROOT без providers. Внешний CONFIG с собственными baseURL, apiKey=public и alias.modelID=glm-5.3. Пакеты

    @opencode/ai/providers/zai
    @opencode/ai/providers/zai/chat
    @opencode/ai/providers/zai-coding-plan
    @opencode/ai/providers/zai-coding-plan/chat

Basic-auth POST /api/experimental/generate/text. По два уникальных prompt/response для каждого пакета. Проверить max_tokens, настроенные заголовки, отсутствие незаданных thinking/effort и неизменность Session/history/inbox. Другой origin ничего не получает. Другие API не вызывать.

**ZT05.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Ready 70 с, HTTP и close 10 с, exit 0, EOF и исчезновение профиля bridge. Прежние тесты не менять.

    cargo test --release --locked --offline --test zai_chat_text --test alibaba_chat_text --test openai_chat_reasoning_continuation --test openai_chat_usage_cache
    python3 tests/test_zai_chat_product.py -v
