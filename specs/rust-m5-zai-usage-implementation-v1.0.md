# Реализация M5.03.r.zai-chat.usage-cache v1.0

6-003.zai-chat.usage-cache. Группа 89, кандидат 2e340bc7e3.

**ZU01.** Обе ячейки наследуют восемь базовых и два общих случая группы 69. Нет выбранных исторических примеров. Без оценки реального облака и списаний.

**ZU02.** Повторить текстовые проверки сохранения нулевого чтения кеша и отсутствующих полей.

**ZU03.** В диалогах проверить нулевые значения reasoningTokens и исходные метаданные. Поддержка promptCacheKey не включена по умолчанию.

**ZU04.** Независимый повтор без записи в тесты и продукт. Сохранить M4, ограничения и очистку. Новый запуск Original не нужен.

## Публичный контракт M5.03.r.zai-chat.usage-cache v1.0

6-003.zai-chat.usage-cache. Повтор без правок.

**ZU01.** Кандидат 2e340bc7e3. Прежние публичные API и loopback fixtures, без изменения профилей.

**ZU02.** Общий usage-cache и Z.AI text. Числовой cacheRead 0 сохраняется. nonCached=input, cacheWrite отсутствует. Отсутствующие поля не заменять нулём.

**ZU03.** Z.AI tools. reasoningTokens 83, затем 26/0/0. Последние нули обязательны как числа. Raw usage под zai отдельно от нормализованных значений.

**ZU04.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Записать результаты отдельно. Сохранить сроки, сокрытие секретов и очистку.

    cargo test --release --locked --offline --test openai_chat_usage_cache --test zai_chat_text --test zai_chat_tools
    python3 tests/test_zai_chat_product.py -v
