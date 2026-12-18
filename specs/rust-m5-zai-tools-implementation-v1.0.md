# Реализация M5.03.r.zai-chat.tools v1.0

6-003.zai-chat.tools. Группа 88, кандидат c35c07556e в rust/target/seq-refactor-worktree.

**ZK01.** Семь общих сценариев Chat и два общих совпадают с Alibaba tools. Повторить без смены профиля. Исторических выбранных примеров нет. Записи относятся к стандартному Z.AI Chat.

**ZK02.** GLM 4.5 без автоматического tool_stream и GLM 5.3 с true. Два replay с фактической историей через общий decoder. Не выбирать legacy по имени модели.

**ZK03.** По 0cb1d0f04e packages/ai/src/protocols/openai-chat.ts:663–668 configured field подразумевает requireReasoning при отсутствии явного override. Обеспечить эффективное правило в обоих Z.AI Chat. Пустое reasoning_content для assistant без reasoning parts добавляется только при преобразовании следующего запроса. Не создавать выдуманный part. Сохранить явное requireReasoning=false, прежний Groq и defaults остальных профилей. Messages/Responses вне области.

**ZK04.** Production только rust/cli/src/openai_chat.rs. Тесты пишет отдельный исполнитель. Сохранить M4, ограничения, правила полномочий и очистку. Новый запуск Original не нужен. Проверки координируются отдельно.

## Публичный контракт M5.03.r.zai-chat.tools v1.0

6-003.zai-chat.tools. Только новый rust/cli/tests/zai_chat_tools.rs и записи под rust/cli/tests/fixtures/zai-chat/.

**ZK01.** Разрешены дословные копии из specs/evidence/rust-m5/6-003.zai-chat.tools/

- glm-4-5-calls-a-tool-without-streaming-arguments.json SHA-256 5f493a2a49af7f6ccec293ee751f4d5d562cc723d7d0d0a0399218d050bb10f3
- glm-5-3-preserves-reasoning-through-a-tool-loop-and-follow-up.json SHA-256 6d89668579a8bf572e977ec159ee7e497fc5ff90215716ea94a2df5d27f19dab

Публичные generate/from_events, свои loopback endpoints, Cargo без внешних env и Bun.

**ZK02.** model.route.id zai-chat, provider zai, generation.maxTokens 4096. Prompt и tools из записи. Воспроизвести исходные байты SSE с [DONE]. GLM 4.5 без providerOptions, без tool_stream, один get_weather для Paris с ID tool-064305c5b5554370a8a47f0d7f4ae007. Причина tool-calls, usage 174/95/269, reasoningTokens 83.

GLM 5.3 providerOptions {reasoningEffort:"high",thinking:{type:"enabled",clear_thinking:false}}. Автоматический tool_stream true с tools. ID get_weather для Paris call_e98551e6b421426f8cc46bbd.

Во втором caller.messages передать исходный user с content строкой, фактическое first_assembled.message из from_events и результат с фактическим ID

    {"role":"tool","content":[{"type":"tool-result","id":"ACTUAL_ID","name":"get_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]}

В третий добавить фактический second_assembled.message и записанный follow-up user со строкой. Без cache hints.

**ZK03.** Полное сравнение четырёх POST bodies. Сохранить исходные строки текста и рассуждения, включая промежуточную арифметическую фразу. В третьем запросе второй assistant имеет reasoning_content:"", хотя from_events не создаёт для него reasoning part. Второй текст «It's currently sunny and 18°C in Paris.», третий «18°C». Причины tool-calls → stop → stop, после первого вызовов нет. Usage 222/96/318(reason26) → 333/13/346(reason0) → 361/4/365(reason0), raw metadata zai.

Отдельно при model.compatibility.requireReasoning=false пустое поле не требуется. Допустим синтетический контроль zai-coding-chat/provider zai-coding-plan по одиночной записи без зачёта внешнего Coding Plan.

**ZK04.** Прежние targets и helper не менять. Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Сохранить сроки и очистку.

    cargo test --release --locked --offline --test zai_chat_tools --test zai_chat_text --test groq_chat_text --test alibaba_chat_tools --test alibaba_chat_text
    python3 tests/test_zai_chat_product.py -v
