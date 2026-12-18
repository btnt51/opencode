# Реализация M5.03.r.moonshot-chat.usage-cache v1.0

6-003.moonshot-chat.usage-cache. Группа 59. Кандидат c36c66f846.

**MU01.** Обе ячейки наследуют восемь базовых и два общих случая группы 69. Сохранить прежние профили. Без оценки реального облака и списаний.

**MU02.** В отдельном HTTP-контроле подтвердить включённый по умолчанию promptCacheKey для moonshot-chat и отсутствие поля при отключении, явном запрете или отсутствии ключа. Не добавлять заголовок xAI.

**MU03.** Повторить Moonshot text/tools с метаданными, учётом рассуждения и тремя случаями заполненного кеша.

**MU04.** Без изменений продукта, только новый тест в пути приложения. Сохранить M4, ограничения и очистку.

## Публичный контракт M5.03.r.moonshot-chat.usage-cache v1.0

6-003.moonshot-chat.usage-cache. Только новый rust/cli/tests/moonshot_chat_usage_cache.rs.

**MU01.** Публичный generate, свой HTTP/SSE listener, без внешнего env или Bun. Сохранить исходные профили openai_chat_usage_cache.

**MU02.** Четыре независимых запроса на основе

    {"model":{"id":"kimi-k3","provider":"moonshotai","route":{"id":"moonshot-chat"}},"prompt":"Hello","promptCacheKey":"session_moonshot_check"}

1. Без указания capability ожидать body.prompt_cache_key точно session_moonshot_check.
2. При cache="none" поле отсутствует.
3. При model.capabilities.promptCacheKey=false поле отсутствует.
4. Без promptCacheKey поле отсутствует.

Во всех случаях нет x-grok-conv-id. Каждый вызов получает собственный корректный SSE-ответ и успешно завершается. Обычный OpenAI-профиль не менять.

**MU03.** Повторить text/tools. K3 max 101 из кеша, K2.6 enabled 23 из кеша, nonCached у обоих 0. Финальный запрос K3 с инструментом 256 из кеша, 169 вне кеша. Отсутствующие счётчики не превращаются в нули. Исходные данные под moonshot отдельно от нормализованных.

**MU04.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Сохранить сроки и очистку.

    cargo test --release --locked --offline --test moonshot_chat_usage_cache --test openai_chat_usage_cache --test moonshot_chat_text --test moonshot_chat_tools
    python3 tests/test_moonshot_chat_product.py -v
