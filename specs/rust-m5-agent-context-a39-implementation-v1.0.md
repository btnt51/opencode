# E6-A5 A39 v1.0 · M5.10.r.command.list.scope

Effect. Два чтения с одной точной записью dc-command, затем отсутствие после снятия, остальные записи сохранены. Нет ранней очистки, один маркер после закрытия.

ctx.command.list() даёт {location,data} с location.directory и массивом {name,description?}. В синхронном ctx.command.transform использовать editor.add({name:"dc-command",description:"fixture command",execute}). execute возвращает Promise<void> либо Effect.void, не вызывать. reload() даёт undefined. Снятие await registration.dispose() либо yield* registration.dispose. list не имеет собственного объявленного отказа. Маркеры принадлежат плагинам, у методов нет своих финализаторов.

В rust/target/seq-refactor-worktree допустима коррекция rust/bridge-host/sdk.ts:595 и связанной адаптации V2 только при воспроизводимом расхождении. Обычный режим делегирует SDK. Не менять Core, агенты, клиент и тесты. Эталон 0cb1d0f04eade50562487292f53f5146cb07734d packages/core/src/{command.ts:55–83,plugin/host.ts:260–264,state.ts,plugin.ts:65–75}, packages/plugin/src/promise/adapter.ts:311–326. Наблюдение specs/evidence/rust-m0r2-plugin-success/domain-v232/runtime36/result.json#/gates/0 для чтения и снятия. Ошибка по коду и общему механизму M0.53. Изоляция M4, CLI, типы, Cargo и регрессии.
