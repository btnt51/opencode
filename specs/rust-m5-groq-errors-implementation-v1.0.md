# Реализация M5.03.r.groq-chat.errors v1.0

6-003.groq-chat.errors. Кандидат b18a12ebac.

**GE01.** Группа 30. Историческая provider.error унаследована, stream.cancel относится к транспорту. Нет выбранных исторических примеров. Точные актуальные назначения включают Groq validation, три общие ошибки, два общих случая и прерывание после префикса. Исторический SC01.CANCEL не переносится.

**GE02.** Без изменений повторить groq_chat_text для валидации, openai_chat_errors для ошибок, кодов и 429, alibaba_chat_errors для регрессии.

**GE03.** Новый контроль Groq с реальными HTTP400 и восстановлением, Break и подтверждением закрытия TCP до выхода процесса. Не дублировать транспорт в продукте.

**GE04.** Только новый тест в пути приложения. Сохранить M4, ограничения, сокрытие секретов, шаги сессии и очистку. Новый запуск Original не нужен.

## Публичный контракт M5.03.r.groq-chat.errors v1.0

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
