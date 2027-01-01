# D106 v1.2 · M5.09.r.experimental.generate.text.error

Дельта к v1.1. Все остальные требования и проверки сохраняются.

D106-R2. Для p/c добавить профили Provider.Info.canonical: Provider.ID.make("openai") с точным JSON v1.1 плюс store:false, Provider.ID.make("nvidia") с точным JSON без store. Проверить оба профиля отдельными экземплярами. Не принимать альтернативные тела и не удалять поля перед сравнением. Сохранить ошибки, повторы, заголовки и очистку. providerID в ошибках остаётся p. Только для pluginText на маршрутах OpenAI Chat и совместимых использовать LanguageModel.update из @opencode/ai. Сохранить явно заданный model.compatibility.supportsStore, иначе перенести определение из Original 0cb1d0f04e:packages/ai/src/protocols/openai-chat.ts:807–817 по provider и baseURL. Не мутировать исходную модель, сохранить остальные опции и overlays, глобальную эвристику, HTTP и прочие клиенты. Путь packages/core/src/generate.ts.
