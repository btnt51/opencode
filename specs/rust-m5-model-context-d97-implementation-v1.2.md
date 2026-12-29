# D97 v1.2 · Дельта к v1.0 · M5.09.r.aisdk.hook.transform-order

D97-R1. Только mode promise. await ctx.aisdk.hook(name, callback, {providerID?}?) возвращает регистрацию. Callback синхронный либо асинхронный, void либо Promise<void>. sdk получает readonly model: Model.Info, package: string, options и изменяемый sdk. language получает readonly model: Model.Info, sdk, options и изменяемый language?: LanguageModelV3. options.name соответствует providerID, присутствуют переданные настройки, headers, body и функция fetch. Можно менять содержимое options. В package передаётся URL фабрики без aisdk:.
D97-R2. Оба события, фильтр, ABC → AC → без обработчиков, повторное снятие B. Свежие headers для каждой инициализации. Итоговый текст подтверждает применение итогового language.
D97-R3. Только Promise await registration.dispose(), штатное закрытие экземпляра с EOF. Остальные условия v1.0 сохранены.
К · pinned Original packages/plugin/src/promise/{aisdk,registration,adapter}.ts, packages/core/src/{aisdk,plugin/host}.ts.
