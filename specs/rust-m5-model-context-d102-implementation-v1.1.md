# E6-D11 D102 v1.1 · M5.09.r.generate.text.error

Дельта к specs/rust-m5-model-context-d102-implementation-v1.0.md. Остальные требования, пути и проверки сохранены.

D102-R1–R3. Допустимы изменения packages/core/src/generate.ts, packages/core/src/plugin/host.ts и при доказанной необходимости packages/plugin/src/** в части ctx.generate.text. Сохранить публичный HTTP-контракт и поведение остальных потребителей Generate.Service. Не распознавать ошибки по тексту. Сохранить типизированную причину для плагина. Не менять Protocol и HttpApi. Проверки типов затронутых пакетов и совместимость HTTP у координатора. К по 0cb1d0f04eade50562487292f53f5146cb07734d, packages/plugin/src/promise/adapter.ts, packages/core/src/{aisdk,model-resolver,generate}.ts. Отклонение Effect.promise передаётся в AISDK, runPromiseWith выбрасывает causeSquash.
