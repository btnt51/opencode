# D106 v1.3 · M5.09.r.experimental.generate.text.error

Дельта к v1.2. Все остальные требования и проверки сохраняются.

D106-R2. Обязательно сохранить также исходный сценарий p/c без canonical со всеми проверками v1.1 без store. Дополнительно для openai проверить settings.store:true с ожидаемым store:true. Без внешней сети. Только для pluginText на маршрутах OpenAI Chat и совместимых использовать LanguageModel.update из @opencode/ai. Сохранить явно заданный model.compatibility.supportsStore, иначе перенести определение из Original 0cb1d0f04e:packages/ai/src/protocols/openai-chat.ts:807–817 по provider и baseURL. Не мутировать исходную модель, сохранить остальные опции и overlays, глобальную эвристику, HTTP и прочие клиенты. Путь packages/core/src/generate.ts.
