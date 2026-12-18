# Реализация M5.03.r.minimax-chat.errors v1.0

6-003.minimax-chat.errors. Группа 45. Кандидат ca0b4792a0.

**ME01.** Четыре унаследованные ошибки и два общих назначения повторить через openai_chat_errors. Для текущей транспортной отмены отдельный сценарий короткого потребления. Не приравнивать к историческому примеру группы 65.

**ME02.** Проверить реальный HTTP400 до разбора потока, отсутствие повтора и восстановление. Подтвердить TCP close при Break и успешный явный запрос того же процесса.

**ME03.** Без изменений продукта. Разрешено выделить общую параметризованную тестовую обвязку для MiniMax и Groq, сохранив сроки, ожидания и восстановление. OpenAI и Alibaba оставить независимыми регрессиями.

**ME04.** Только три пути приложения. Сохранить M4, ограничения, сокрытие секретов и очистку. Новый запуск Original не нужен.

## Публичный контракт M5.03.r.minimax-chat.errors v1.0

6-003.minimax-chat.errors. Только rust/cli/tests/minimax_chat_errors.rs, rust/cli/tests/support/chat_error_checks.rs и адресное переиспользование общего кода в rust/cli/tests/groq_chat_errors.rs.

**ME01.** Сохранить проверки openai_chat_errors для HTTP400, повреждённого события, вызова без имени, неподдерживаемого медиа, кода ошибки и 429. Прежние профили и ожидания не менять.

**ME02.** Публичные generate и stream с собственным /v1/chat/completions. Caller

    {"model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},"prompt":"Say hello.","generation":{"maxTokens":20},"providerOptions":{"thinking":{"type":"disabled"}}}

Проверить max_completion_tokens 20, reasoning_split true, thinking disabled, stream и stream_options.include_usage true, без tools/store. HTTP400 с {"error":{"message":"Bad request","type":"invalid_request_error"}} → PROVIDER_FAILED, reason InvalidRequest, status 400, message Bad request. Один запрос. Следующий явный корректный вызов даёт уникальный текст.

В дочернем процессе сервер отдаёт один Hello frame и удерживает тело. Callback получает только step-start/index 0 и возвращает Break(()). Stream успешно завершается. Сервер подтверждает TCP EOF/reset за 3000 мс после завершения потребителя, без release и автоматического запроса. Следующий явный запрос того же процесса успешен.

**ME03.** Child/scope до 10000 мс, parent собирает child. После остановки listener ECONNREFUSED за 3000 мс. Общий watchdog 40000 мс. Удалять только успешно созданный собственный root до внешней уборки. Можно выделить параметризованный helper из Groq в указанный support-файл с сохранением всех его проверок.

**ME04.** Из rust/cli, Cargo без внешних env и Bun, Python с прежними абсолютными OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH.

    cargo test --release --locked --offline --test minimax_chat_errors --test groq_chat_errors --test openai_chat_errors --test alibaba_chat_errors
    python3 tests/test_minimax_chat_product.py -v
