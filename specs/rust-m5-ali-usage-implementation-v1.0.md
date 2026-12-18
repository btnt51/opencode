# Реализация M5.03.r.alibaba-chat.usage-cache v1.0

Группа 4. Продукт rust/target/seq-refactor-worktree на 0d32136a39.

**AC01. Границы.** Обе ячейки наследуются от OpenAI Chat, условны и без отдельных исторических примеров. Текущие восемь сценариев и два общих случая идентичны группе 69. Их проверка не доказывает облачное исполнение Alibaba.

**AC02. Общий контракт.** Использовать без изменений openai_chat_usage_cache с исходными профилями.

**AC03. Композиция.** Прежние записи Qwen проверяют учёт usage и расположение cache_control на актуальной части истории. В named у исходных данных нет reasoning_tokens, отсутствие нормализованного поля нужно проверить отдельным утверждением в существующем тесте. Остальные результаты и фактические сообщения не изменять.

**AC04. Независимая проверка.** Повторить целевые тесты по приложению и сверить неизменность продукта и записей с кандидатом. Подтвердить результаты на одном бинарнике.

**AC05. Поставка.** Production не меняется. Единственное новое утверждение принадлежит тестировщику, проверки запускает координатор. Не добавлять API, не менять учёт Session и разрешения.

## Публичный контракт M5.03.r.alibaba-chat.usage-cache v1.0

Псевдоним 6-003.alibaba-chat.usage-cache. Разрешена единственная адресная правка rust/cli/tests/alibaba_chat_tools.rs.

**AC01. Область.** На предоставленном кандидате повторить проверки через loopback HTTP/SSE и публичные openai_chat::generate/from_events. Не использовать внешние сервисы и реальные секреты.

**AC02. Восемь общих сценариев и два общих случая обработки событий.** Сохранить неизменённый openai_chat_usage_cache. Он проверяет разрешение prompt_cache_key, его отсутствие при отключении кеша и без capability, xAI affinity header, отсутствие двойного учёта reasoning, стоимость Copilot, отбрасывание неверной стоимости, metadata/replay, чередование фрагментов и приоритет итогового usage. Для usage 5/2/7 ожидается nonCachedInputTokens=5. Отсутствующие cache/reasoning counters не превращаются в нули. Исходный usage остаётся в metadata.

**AC03. Alibaba.** Повторить alibaba_chat_text и alibaba_chat_tools. Они проверяют запросы Qwen, место cache_control, исходный usage под alibaba, выбор функции и три последовательных обращения с фактическими assistant messages. Ожидаемые input/output/total для text 32/5/37, named 288/19/307, loop 350/104/454 → 482/80/562 → 587/14/601. В loop reasoningTokens 42/61/8. Reasoning читается через from_events(result.events).reasoning. В qwen_named_choice_matches_recorded_wire_and_response добавить только проверку отсутствия поля reasoningTokens в нормализованном usage через get(...).is_none(). Отличать отсутствие от null и 0. Все прочие проверки оставить неизменными.

**AC04. Команды из rust/cli.**

```text
cargo test --release --locked --offline --test openai_chat_usage_cache --test alibaba_chat_text --test alibaba_chat_tools
python3 tests/test_alibaba_chat_product.py -v
```

Прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и изолированный профиль без дополнительного PYTHONPATH.

**AC05. Результат.** Сохранить сроки, проверки закрытия и прежние профили OpenAI, xAI и DeepSeek. Подтверждается нормализация контролируемых данных без заявления о фактических облачных списаниях или попадании в кеш.
