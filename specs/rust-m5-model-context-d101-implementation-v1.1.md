# E6-D11 D101 v1.1 · M5.09.r.generate.text.transform-order

Дельта к specs/rust-m5-model-context-d101-implementation-v1.0.md. Остальные требования, пути и проверки сохранены.

D101-R1/R2. В ctx.model.transform через editor.update изменить modelID на Model.ID.make("mapped"), сохранив id:"m". При запросе p/m локальный SDK должен получить "mapped". После снятия или закрытия области повторный запрос p/m передаёт "m". Проверять журнал SDK, точный результат, прежние проверки default и финализации. D104 выполнить оба исхода.

Original 0cb1d0f04eade50562487292f53f5146cb07734d, packages/schema/src/model.ts:119, packages/plugin/src/effect/model.ts, packages/core/src/aisdk.ts:330,365 и generate.ts:173–190. Исправления только при доказанном расхождении.
