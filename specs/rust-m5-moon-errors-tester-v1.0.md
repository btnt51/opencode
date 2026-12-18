# Публичный контракт M5.03.r.moonshot-chat.errors v1.0

6-003.moonshot-chat.errors. Только новый rust/cli/tests/moonshot_chat_errors.rs.

**ME01.** Повторить неизменённый openai_chat_errors для ошибок HTTP, протокола и отсутствующего имени, публичных кодов и 429. Прежние профили не менять.

**ME02.** Публичный generate, model {id:"kimi-k2.6",provider:"moonshotai",route:{id:"moonshot-chat"}}, providerOptions.thinking {type:"enabled",keep:42}. Ожидать Err code INVALID_REQUEST, reason InvalidRequest, безопасное сообщение с подстрокой keep без отражения значения или документа. Ноль TCP-подключений.

**ME03.** Для HTTP и отмены

    {"model":{"id":"kimi-k3","provider":"moonshotai","route":{"id":"moonshot-chat"}},"prompt":"Say hello.","generation":{"maxTokens":20}}

Свой /v1/chat/completions. Полное тело содержит model, user message, stream=true, stream_options.include_usage=true, max_tokens 20. Без thinking/reasoning_effort/store/tools.

HTTP400 JSON Bad request → PROVIDER_FAILED/InvalidRequest/status400/message Bad request, один запрос. Следующий явный корректный вызов успешен.

Разрешён публичный тестовый helper chat_error_checks::run_cancel_case(CancelCase{test_name,api_path,cancel_caller,cancel_body,recovery_caller,recovery_body,recovery_text}) из support/chat_error_checks.rs. Задать собственные Moonshot callers/bodies и уникальный recovery text.

Только step-start перед Break/Ok. Удержанный body без release, TCP EOF/reset за 3000 мс, успешный запрос того же child. Scope/child до 10000 мс, родитель собирает процесс. После остановки listener ECONNREFUSED за 3000 мс. Общий watchdog 40000 мс. Удалять только успешно созданный собственный root до внешней уборки.

**ME04.** Из rust/cli. Helper и прежние тесты не менять. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH.

    cargo test --release --locked --offline --test moonshot_chat_errors --test moonshot_chat_text --test openai_chat_errors --test minimax_chat_errors
    python3 tests/test_moonshot_chat_product.py -v
