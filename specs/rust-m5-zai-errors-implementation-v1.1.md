# Реализация M5.03.r.zai-chat.errors v1.1

6-003.zai-chat.errors. Группа 85. Кандидат 2e340bc7e3 в rust/target/seq-refactor-worktree.

**ZE01.** Четыре общие ошибки, два общих назначения и отмена после префикса. Нет исторического выбранного примера. SC01.CANCEL не переносится.

**ZE02.** Записанный код 1210 должен дойти до HTTP без локального запрета disabled thinking. Сохранить публичную диагностику и отсутствие повтора.

**ZE03.** Сохранить границу отмены, TCP close, восстановление в том же процессе, очистку и сроки. Профиль проверит отдельный тестер.

**ZE04.** Production только rust/cli/src/openai_chat.rs. Сохранить M4, ограничения и сокрытие секретов. Проверки приложения координируются отдельно. Новый запуск Original не нужен.

**ZE05.** Дополнительно к матрице четыре подтверждённых случая passingTitles 1620–1623, pin 0cb1d0f04e packages/ai/src/provider-error.ts и test/provider-error.test.ts. Общий classifier должен различать квоту и временный 429 по тексту до общего RateLimit, включая исключения token_quota_exceeded и rate limit exhausted. Учесть китайский и английский prompt overflow, исключения throttling и clientScoped. Сигнал policy по тексту только в объяснении провайдера при клиентском статусе либо без него. Не вводить таблицу полных тестовых строк либо классификацию по числовому коду без контекста. Сохранить retryability, provider_code, redaction и остальные профили.

## Публичный контракт M5.03.r.zai-chat.errors v1.1

6-003.zai-chat.errors. Только новый rust/cli/tests/zai_chat_errors.rs и копия записи под rust/cli/tests/fixtures/zai-chat/.

**ZE01.** Повторить openai_chat_errors без изменения профиля для HTTP, протокола, вызова без имени, неподдерживаемого медиа, кода и 429.

**ZE02.** Разрешена дословная копия specs/evidence/rust-m5/6-003.zai-chat.errors/glm-5-3-rejects-disabled-thinking.json SHA-256 5cdac888ac33e9133373cb47f608141342c939b2cb0d636183b882606b48d454. model glm-5.3/provider zai/route.id zai-chat, записанный prompt, maxTokens 4096, providerOptions.thinking {type:"disabled"}. Полный POST /api/paas/v4/chat/completions body равен записи. Декодировать response.body из base64, вернуть HTTP400 с исходными байтами без content-type.

Проверить classify_failure и generate. code PROVIDER_FAILED, reason InvalidRequest, provider_code Some("1210"), status Some(400), is_retryable false, classification и retry_after_ms None. Message точно как в декодированном теле, safe_body {error:{code:"1210",message:MESSAGE}}. Ровно один запрос. Следующий явный корректный вызов без disabled thinking успешен.

**ZE03.** Переиспользовать support/chat_error_checks.rs run_cancel_case(CancelCase{…}) без правок. База api_path="/api/paas/v4". Z.AI glm-5.3, maxTokens 20 без providerOptions/tools. Ожидаемое тело model, user message, stream/include_usage true, max_tokens 20. Только step-start перед Break/Ok, удержанный поток без release. TCP EOF/reset за 3000 мс, восстановление в том же child, scope до 10000 мс, ECONNREFUSED за 3000 мс после остановки listener, watchdog 40000 мс, сбор child и удаление только собственного root.

**ZE04.** Из rust/cli. Cargo без внешних env и Bun. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Старые тесты и helper не менять.

    cargo test --release --locked --offline --test zai_chat_errors --test zai_chat_text --test openai_chat_errors --test minimax_chat_errors
    python3 tests/test_zai_chat_product.py -v

**ZE05.** Через classify_failure(status, body, retry_after_ms, None) проверить JSON {error:{code,message}}. Сохранять безопасный provider_code. Из следующих категорий retryable только RateLimit. На 429 ожидать QuotaExceeded для

- 1113 Insufficient balance or no resource package. Please recharge.
- 1308 Usage limit reached for 5 hours. Your limit will reset at 2026-10-01 00:00:00
- 1309 Your GLM Coding Plan package has expired and is temporarily unavailable. You can resume using it after renewing the subscription on the official website.
- 1310 Weekly/Monthly Limit Exhausted. Your limit will reset at 2026-10-01 00:00:00
- 1311 Your current subscription plan does not yet include access to glm-5
- 1314 Your enterprise package has expired. Please contact your enterprise administrator.

На 400/1261 Prompt 超长 и Prompt too long → InvalidRequest/context-overflow. Варианты 1309 и 1261 также проверить в обёртке {type:"error",error:{type:TYPE,code,message:"[CODE][MESSAGE][ID]"}}. Для 1309 type rate_limit_error, ID 20260929132151e73af01340d54b58. Для 1261 type invalid_request_error, сообщение Prompt too long и ID 2026092913.

На 400/1301 «System detected potentially unsafe or sensitive content in input or generation. Please avoid using prompts that may generate sensitive content. Thank you for your cooperation.» → ContentPolicy. Этот текст на 500 либо только в постороннем поле при error.message="Bad request" на 400 не даёт ContentPolicy.

429/1302 Rate limit reached for requests, 429/1305 The service may be temporarily overloaded, please try again later и 429 token_quota_exceeded с per-minute throttle → RateLimit. Реальный HTTP также для 1113/429 и 1301/400, один запрос без повтора.
