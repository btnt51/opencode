# E6-D12 D110 v1.2 · M5.09.r.experimental.generate.image.error

Дельта к specs/rust-m5-model-context-d110-implementation-v1.1.md. Остальные требования и проверки сохранены.

D110-R2. Отдельный постоянный 503, ровно четыре POST, последнее сообщение передаётся в Generate.ProviderRequestError overloaded. timeoutMs=40000, driver timeout 45. Отдельно 503 с x-should-retry:false и Retry-After: 2 даёт retryAfterMs:2000. С обоими заголовками retry-after-ms: 12.25 и Retry-After: 2 ожидается 13. Без измерений времени.

К по 0cb1d0f04eade50562487292f53f5146cb07734d. В packages/ai/src/route/executor.ts восстановить clampRetryAfterMs для числовых миллисекунд, секунд и даты. Округление вверх с ограничением [0,Number.MAX_SAFE_INTEGER]. retry-after-ms приоритетнее Retry-After. Не менять backoff ради тестов. Без правок тестов. Запуски у координатора.
