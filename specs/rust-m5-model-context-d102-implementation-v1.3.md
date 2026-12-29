# E6-D11 D102 v1.3 · M5.09.r.generate.text.error

Дельта к specs/rust-m5-model-context-d102-implementation-v1.2.md. Остальные требования, пути и проверки сохранены.

D102-R1/R2/R3. Добавить доступную q/m:image. Запрос отсутствующей p/m сохраняет Generate.ModelNotFoundError. Для p/video и p/decision ожидать Generate.UnsupportedModelError, соответствующие ID, capability:"chat" и p/video is a video model, not a chat model либо p/decision is a decision model, not a chat model. Сохранить image-сценарий, отсутствие запусков модели при отказах и успешную генерацию после каждого.

Original 0cb1d0f04eade50562487292f53f5146cb07734d, packages/schema/src/model.ts:119, packages/plugin/src/effect/model.ts, packages/core/src/aisdk.ts:330,365 и generate.ts:173–190. Исправления только при доказанном расхождении.
