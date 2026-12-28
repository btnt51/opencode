# E6-D1 D01 v1.0 · M5.09.r.provider.get.transform-order

D01-R1. Только promise. get возвращает точные записи обоих провайдеров.
D01-R2. Сохранить полный исходный ctx.provider.list() формы {location,data} с текущим location.directory. В синхронном callback ctx.provider.transform использовать editor.add({info:{id,name,activation,package:""},models:[]}) с уникальными ID для enabled и disabled. get({providerID}) находит обе записи по отдельности. list() содержит активную ровно раз, отключённую исключает. Сверить полные Info и {location,data}, неизменность исходных записей, два чтения без повторного вызова callback. Порядок чтений свободный.
D01-R3. У методов нет собственной области или финализатора. Маркер владельца отсутствует до instance.dispose, затем ровно один. Для сбоя преобразования виновник закрывается при отключении. Проверить EOF и выход 0.

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts и main.ts передают плагину контекст SDK, проверять ctx.provider.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/provider.ts:9,120–134, plugin/src/effect/provider.ts:6–36, core/src/plugin/host.ts:202–230, core/src/provider.ts:399–400,469–493,518–519, core/src/state.ts:191–270, core/src/plugin.ts:64–95,201–249.
- Н в specs/evidence/ — rust-m0r2-plugin-success/server-registry-v232/runtime50/result.json, domain-v232/runtime36/result.json. Отключение и очистка общего реестра по M0r3 registry-17, replacement-instructions-v232 и M0r4 failure-cleanup. Не выдавать их за прямые наблюдения сбоя provider при повторе.
Зависимость M5.09.r000. Только при подтверждённом расхождении разрешена коррекция rust/bridge-host/sdk.ts и main.ts, при необходимости транспорта rust/cli/src/. Не менять Original, Core, тесты и документы. При совпадении изменений не требуется. Проверки CLI, M4, типы Bun, Cargo и регрессии у координатора.
