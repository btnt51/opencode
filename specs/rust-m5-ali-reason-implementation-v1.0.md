# Реализация M5.03.r.alibaba-chat.reasoning-continuation v1.0

Псевдоним 6-003.alibaba-chat.reasoning-continuation. Кандидат 2b84252070 в rust/target/seq-refactor-worktree.

**AR01. Основание.** Исторические ячейки условны и без отдельных примеров. Reasoning прямой, continuation наследуется от OpenAI Chat. Для текущего reasoning четыре именованных и два общих сценария группы 66. Continuation задан исходниками, без отдельного наблюдения. Использовать релиз 0cb1d0f04e, наблюдения ec718a9f и повтор Rust. Новый Original не нужен.

**AR02. Общая обработка.** Неизменённый openai_chat_reasoning_continuation сохраняет исходные профили и проверяет все шесть назначений.

**AR03. Композиция.** Три явных generate с фактическими сообщениями и идентификатором в Qwen loop. Сравнить полные тела с записью, включая reasoning_content, arguments и место cache_control. Первые две строки рассуждений и текста сверить с записанной историей.

**AR04. Интеграция.** Продуктовый сценарий и alibaba_chat_text подтверждают подключение разовой генерации. Получение фактической погоды, автоматический цикл Session и облачные вызовы не входят в область.

**AR05. Поставка.** Только запуск по приложению и фиксация неизменности входов, кандидата, результатов и уборки. Изменений production и тестов нет.

## Публичный контракт M5.03.r.alibaba-chat.reasoning-continuation v1.0

Псевдоним 6-003.alibaba-chat.reasoning-continuation. Только повтор существующих проверок.

**AR01. Граница.** Публичные openai_chat::generate/from_events, собственные loopback HTTP/SSE и локальные записи. Каждый generate выполняет один запрос. Следующий вызов инициируется явно с переданной историей.

**AR02. Общие случаи.** Неизменённый openai_chat_reasoning_continuation проверяет позднюю подпись, сводку Kimi, заданное поле модели, неизвестный формат, чередование содержимого и окончательное значение при завершении фрагмента. Строки reasoning "I should compare..." и "First summary.Second summary." должны совпасть. Сохраняются отдельные части, порядок и метаданные.

**AR03. Qwen.** Повторить qwen_tool_dialogue_replays_actual_assistant_messages из alibaba_chat_tools с локальной записью qwen-loop.json SHA-256 998da2c7b00d799fcaa1bfe8880b9fd04650f1752b33019ecdce38eefe39a5b8. Три реальных POST, полные тела, фактические сообщения assistant, идентификатор call_1a3fc0a71cd14b3793237d77 для get_weather/Paris и предоставленного результата. Первый reason tool-calls, последующие stop. Финальный text "18°C", reasoning "The tool reported 18°C." из from_events(result.events). Во втором и третьем ответах нет завершённых новых вызовов.

**AR04. Продукт.** Повторить alibaba_chat_text и test_alibaba_chat_product.py. Проверить совпадение Qwen с [DONE] и чистым EOF, отсутствие reasoning parts при выключенном thinking, сохранность состояния и завершение процесса.

**AR05. Проверки из rust/cli.** Изолированные профили, абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST без PYTHONPATH. Файлы не менять.

```text
cargo test --release --locked --offline --test openai_chat_reasoning_continuation --test alibaba_chat_tools --test alibaba_chat_text
python3 tests/test_alibaba_chat_product.py -v
```
