# Публичный контракт M5.03.r.moonshot-chat.reasoning-continuation v1.0

6-003.moonshot-chat.reasoning-continuation. Повтор без правок.

**MN01.** Кандидат 575524acd4, прежние публичные API и loopback fixtures.

**MN02.** Повторить text/tools. Проверить полные строки рассуждения, thinking/effort и исходные настройки. Следующие запросы используют фактические объекты .message из from_events. Все generate явные.

**MN03.** Повторить общий набор без смены профилей. Chat не подтверждает исполнение Messages и Responses.

**MN04.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Записать результаты отдельно. Сохранить сроки, сокрытие секретов и очистку.

    cargo test --release --locked --offline --test moonshot_chat_text --test moonshot_chat_tools --test openai_chat_reasoning_continuation
    python3 tests/test_moonshot_chat_product.py -v
