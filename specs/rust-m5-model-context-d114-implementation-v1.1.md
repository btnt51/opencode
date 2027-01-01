# E6-D12 D114 v1.1 · M5.09.r.experimental.generate.decisions.error

Дельта к specs/rust-m5-model-context-d114-implementation-v1.0.md. Остальные требования и проверки сохранены.

D114-R2. HTTP 200 и все правильные имена, но по отдельности чужой choice, неполные вероятности, другой тип ответа, score вне шкалы, нечисловой ключ "bad" вместо уровня. Ожидать Generate.ProviderRequestError, providerID p, reason provider, message Decision answers do not match the requested questions, без status и retryAfterMs. После каждого отказа успешный запрос. Для отсутствующего имени сохранить прежнее сообщение System One answers do not match the requested questions.

К по 0cb1d0f04eade50562487292f53f5146cb07734d. В packages/ai/src/{protocols/system-one,decision-client}.ts проверять ключи score до создания типизированного ответа. Типизированная ошибка для нечислового ключа — уточнение ревью. Сохранить различие ошибок полного и неполного набора имён. Без правок тестов. Запуски у координатора.
