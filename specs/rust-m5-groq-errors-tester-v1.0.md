# Публичный контракт M5.03.r.groq-chat.errors v1.0

6-003.groq-chat.errors. Писать только rust/cli/tests/groq_chat_errors.rs.

**GE01.** Прежние публичные generate/stream. Собственные loopback listeners без внешнего сервиса и Bun в Cargo.

**GE02.** Сохранить неизменённые наборы ниже, включая отказ неправильным типам Groq до обращения к сети.

**GE03.** Caller

```json
{"model":{"id":"openai/gpt-oss-20b","provider":"groq","route":{"id":"groq-chat"}},"prompt":"Say hello.","generation":{"maxTokens":20},"providerOptions":{"includeReasoning":false}}
```

POST /openai/v1/chat/completions, max_completion_tokens 20, include_reasoning false, без reasoning_format/tools/store.

1. HTTP400 JSON error Bad request → Err PROVIDER_FAILED, reason InvalidRequest, status 400, message Bad request, один запрос. Следующий явный корректный вызов даёт собственный уникальный текст.
2. В самостоятельном дочернем процессе сервер отдаёт один Hello content frame и удерживает body без terminal/EOF. Callback получает только step-start/index 0 и возвращает Break(()). Stream успешно завершается. Приёмник подтверждает TCP EOF/reset за 3000 мс после завершения потребителя, без release и автоматического запроса. Следующий явный корректный вызов того же процесса успешен. Использовать различимые prompt.

Завершение scope/child за 10000 мс, parent собирает child. После остановки listener ECONNREFUSED за 3000 мс. Общий watchdog 40000 мс. Удалять только успешно созданный собственный root до внешней уборки.

**GE04.** Из rust/cli с прежними абсолютными переменными для Python

```text
cargo test --release --locked --offline --test groq_chat_errors --test groq_chat_text --test openai_chat_errors --test alibaba_chat_errors
python3 tests/test_groq_chat_product.py -v
```
