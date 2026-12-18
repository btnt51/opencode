# Публичный контракт M5.03.r.minimax-chat.usage-cache v1.0

6-003.minimax-chat.usage-cache. Повтор без правок.

**MC01.** Кандидат ca0b4792a0. Публичные loopback fixtures, без внешнего сервиса.

**MC02.** Сохранить исходные профили для проверки ключа кеша, учёта и стоимости, пространства метаданных, повтора истории и двух общих сценариев свёртки.

**MC03.** Для текста MiniMax 179/3/182, nonCached 51 и cacheRead 128. Для инструментов 428/75/503 → 304/40/344. Нет reasoningTokens, в том числе в виде 0 или null. Полная исходная статистика под minimax.

**MC04.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Записать результаты отдельно. Сохранить сроки, сокрытие секретов и очистку.

    cargo test --release --locked --offline --test openai_chat_usage_cache --test minimax_chat_text --test minimax_chat_tools
    python3 tests/test_minimax_chat_product.py -v
