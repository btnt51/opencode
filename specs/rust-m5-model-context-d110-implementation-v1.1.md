# D110 v1.1 · M5.09.r.experimental.generate.image.error

Дельта к specs/rust-m5-model-context-d110-implementation-v1.0.md. Остальные требования и пути сохранены.

D110-R2. Два независимых сценария с различимыми prompt на локальном сервере. Ответ 503 {"error":{"message":"fixture busy"}}, затем 200 с валидной PNG. Один вызов image, ровно два POST с одинаковыми путём и JSON, точный успешный результат. Такой же 503 с HTTP-заголовком x-should-retry: false, без Retry-After. Ровно один POST, ошибка _tag:"Generate.ProviderRequestError", providerID:"p", reason:"overloaded", status:503, message:"fixture busy", без retryAfterMs. Следующий самостоятельный вызов успешен.

Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/{generate,model-retry}.ts и packages/ai/src/{provider-error,schema/errors}.ts. Применить retryOneShot до преобразования ошибки. Сохранить раздельные задержки, лимит 3 и Retry-After. Загрузка URL вне повтора. Не менять глобальную политику остальных операций.
