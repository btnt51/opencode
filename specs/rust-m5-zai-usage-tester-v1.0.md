# Публичный контракт M5.03.r.zai-chat.usage-cache v1.0

6-003.zai-chat.usage-cache. Повтор без правок.

**ZU01.** Кандидат 2e340bc7e3. Прежние публичные API и loopback fixtures, без изменения профилей.

**ZU02.** Общий usage-cache и Z.AI text. Числовой cacheRead 0 сохраняется. nonCached=input, cacheWrite отсутствует. Отсутствующие поля не заменять нулём.

**ZU03.** Z.AI tools. reasoningTokens 83, затем 26/0/0. Последние нули обязательны как числа. Raw usage под zai отдельно от нормализованных значений.

**ZU04.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Записать результаты отдельно. Сохранить сроки, сокрытие секретов и очистку.

    cargo test --release --locked --offline --test openai_chat_usage_cache --test zai_chat_text --test zai_chat_tools
    python3 tests/test_zai_chat_product.py -v
