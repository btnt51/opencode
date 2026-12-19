# Реализация M5.03.r.meta-messages.reasoning-continuation v1.0
Группа 36, база 76db56de43, шесть inherited и два shared. MR01–05. Достаточно независимого повтора принятых проверок без изменения файлов. Подтвердить статически порядок и передачу непрозрачного блока. Не менять файлы. Сохранить исходные профили, M4, ограничения и redaction. Нового Original не требуется. Запуски выполняет координатор.

## Публичный контракт M5.03.r.meta-messages.reasoning-continuation v1.0
Выполнить независимый повтор существующих публичных проверок без изменения файлов.
MR01. Повторить anthropic_messages_reasoning_continuation со всеми исходными assertions и профилями.
MR02. Повторить openai_chat_reasoning_continuation, включая interleaved parts/end metadata, замену только собственного authoritative fragment и полное reasoning «First summary.Second summary.».
MR03. Повторить meta_messages_text. Обе записи сохраняют точное непустое providerMetadata.meta.redactedData. Повторить meta_messages_tools. Ровно два настоящих POST, фактическое собранное assistant через from_events, оба полных request bodies, opaque replay state и принятые usage проверки.
MR04. Сохранить redactedData без замены на thinking signature, декодирования или нормализации.
MR05. Повторить прежний product test. Сохранить все проверки авторизации, ограничений и cleanup. Новых тестовых файлов или входов не требуется. Запуск из rust/cli cargo test --release --locked --offline --test meta_messages_text --test meta_messages_tools --test anthropic_messages_reasoning_continuation --test openai_chat_reasoning_continuation и python3 tests/test_meta_messages_product.py -v. Координатор запускает проверки в изолированной сети.
