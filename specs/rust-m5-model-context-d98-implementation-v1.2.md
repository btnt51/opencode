# E6-D11 D98 v1.2 · M5.09.r.aisdk.hook.error

Дельта к specs/rust-m5-model-context-d98-implementation-v1.1.md. Остальные требования, пути и проверки сохранены.

D98-R2/R3. Считать реальные обращения к doGenerate/doStream. Оба отказа B не добавляют записей в журнал модели. При отказе SDK ни один обработчик language не вызывается. После снятия B проверить AC, точный prompt, единственный успешный вызов модели и ответ.

Original 0cb1d0f04eade50562487292f53f5146cb07734d, packages/schema/src/model.ts:119, packages/plugin/src/effect/model.ts, packages/core/src/aisdk.ts:330,365 и generate.ts:173–190. Исправления только при доказанном расхождении.
