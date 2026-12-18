# Публичный контракт M5.03.r.groq-chat.usage-cache v1.0

6-003.groq-chat.usage-cache. Повтор без правок.

**GC01.** Кандидат d35e7ec454. Прежние публичные API и локальные HTTP/SSE без внешнего сервиса.

**GC02.** openai_chat_usage_cache проверяет восемь базовых и два общих сценария. Отсутствующие счётчики не превращаются в нули. Исходные метаданные отделены от нормализованных значений.

**GC03.** Groq text даёт 78/20/98, nonCached 78, reasoning 10, исходные данные groq без счётчиков кеша. Qwen 326/54/380 → 426/34/460. GPT-OSS 169/37/206 с reasoning 14 → 224/15/239 без reasoningTokens. Выход уже включает рассуждение. Внешнее кеширование и счета не оцениваются.

**GC04.** Из rust/cli с прежними абсолютными OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST для Python.

```text
cargo test --release --locked --offline --test openai_chat_usage_cache --test groq_chat_text --test groq_chat_tools
python3 tests/test_groq_chat_product.py -v
```

**GC05.** Сохранить сроки, контроль очистки и ожидания. Отдельно записать итоги каждой группы и e2e.
