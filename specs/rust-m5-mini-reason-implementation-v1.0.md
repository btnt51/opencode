# Реализация M5.03.r.minimax-chat.reasoning-continuation v1.0

6-003.minimax-chat.reasoning-continuation. Группа 46. Кандидат ca0b4792a0.

**MR01.** Reasoning direct, continuation inherited без самостоятельных текущих примеров. Нет выбранных исторических примеров. Сценарий unknown details группы 66 здесь не назначен.

**MR02.** Повторить MiniMax text с отключённым thinking, reasoning_split и tools с исходными настройками. Подтвердить передачу фактического assistant и единственной объединённой детали без навязанного compatibility.reasoningField.

**MR03.** Части Messages adaptive без output_config и Responses minimal без include остаются K у AnthropicMessages и OpenResponses. Проверить late signature, Kimi replay, объявленное поле и два общих случая.

**MR04.** Повтор проверок без записи в продукт или тесты. Сохранить M4, ограничения и очистку. Новый запуск Original не нужен.

## Публичный контракт M5.03.r.minimax-chat.reasoning-continuation v1.0

6-003.minimax-chat.reasoning-continuation. Повтор без правок.

**MR01.** Проверять ca0b4792a0 через прежние публичные API и loopback fixtures.

**MR02.** MiniMax text/tools должны сохранить как отключённое, так и исходное автоматическое рассуждение. Полное поле доступно через from_events(result.events).reasoning. Второй запрос использует фактическое сообщение ассистента, включая структурированные метаданные. Два явных generate.

**MR03.** Повторить общий набор без смены профилей. Chat не подтверждает исполнение Messages или Responses.

**MR04.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Записать результаты отдельно. Сохранить сроки, сокрытие секретов и очистку.

    cargo test --release --locked --offline --test minimax_chat_text --test minimax_chat_tools --test openai_chat_reasoning_continuation
    python3 tests/test_minimax_chat_product.py -v
