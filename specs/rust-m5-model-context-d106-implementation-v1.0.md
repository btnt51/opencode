# E6-D12 D106 v1.0 · M5.09.r.experimental.generate.text.error

Наследовать R1–R3 из specs/rust-m5-model-context-d102-implementation-v1.3.md со всеми предыдущими дельтами. Заменить ID, пути и целевой вызов на ctx.experimental.generate.text.
D106-R1. Обязательный ctx.experimental.generate.text({prompt,model?:{providerID,id,variant?}}) возвращает ровно {text}. Сохранить публичные импорты предшественника.
D106-R2. Проверить p/m при наличии q/m:image, несовместимые p/i, p/video, p/decision, полные поля ошибок согласно D102 v1.3. После каждого отказа успешный запрос, без вызова модели на ошибочной ссылке.
D106-R3. Сохранить проверки очистки и EOF, один маркер владельца при закрытии экземпляра. D107 штатное закрытие области, D108 ошибка и прерывание по отдельности. M4, без внешнего трафика.

Продукт rust/target/seq-refactor-worktree. Обязательный метод обоих публичных типов контекста. Сохранить experimental.terminal.read и generate.text. Promise и Effect используют прежнюю семантику преобразования и ошибок. Исправлять расхождения только в packages/plugin/src/{promise/plugin,promise/adapter,effect/plugin}.ts и packages/core/src/plugin/host.ts. Не менять HTTP, клиент, Protocol, тесты. Запуски у координатора.
К по 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/plugin/host.ts:285–323, packages/plugin/src/{effect/plugin,promise/plugin,promise/adapter}.ts, packages/core/src/generate.ts. Н 6-011 /tasks/148, M5.09.r000, runtime46 server-forwarding-v232, строки 403/14, typed-service-boundary, SC.PLUGIN. Наблюдения подтверждают пересылку, отдельные Rust-проверки обязательны.
