# E6-D1 D11 v1.2 · M5.10.r.provider.reload.scope

D11-R1. Только effect. Порядок reload и снятие без закрытия владельца.
D11-R2. reload() даёт undefined. Вести журнал двух неизменяющих callback. При явном reload оба повторяются ровно по разу в порядке регистрации, после снятия первого только второй, после снятия обоих никто. Отделять журнал каждого reload от вызовов при снятии, повторное снятие не меняет журнал. Полный список неизменен. Promise await registration.dispose(), Effect yield* registration.dispose. Число вызовов setup не фиксировать.
D11-R3. У методов нет собственной области или финализатора. Маркер владельца отсутствует до instance.dispose, затем ровно один. Для сбоя преобразования виновник закрывается при отключении. Проверить EOF и выход 0.

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts и main.ts передают плагину контекст SDK, проверять ctx.provider.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/provider.ts:9,120–134, plugin/src/effect/provider.ts:6–36, core/src/plugin/host.ts:202–230, core/src/provider.ts:399–400,469–493,518–519, core/src/state.ts:191–270, core/src/plugin.ts:64–95,201–249.
- Н в specs/evidence/ — rust-m0r2-plugin-success/server-registry-v232/runtime50/result.json, domain-v232/runtime36/result.json. Отключение и очистка общего реестра по M0r3 registry-17, replacement-instructions-v232 и M0r4 failure-cleanup. Не выдавать их за прямые наблюдения сбоя provider при повторе.
Зависимость M5.10.r000. Только при подтверждённом расхождении разрешена коррекция rust/bridge-host/sdk.ts и main.ts, при необходимости транспорта rust/cli/src/. Не менять Original, Core, тесты и документы. При совпадении изменений не требуется. Проверки CLI, M4, типы Bun, Cargo и регрессии у координатора.

D11-R2b. В Effect-плагине непосредственно после каждого get/list, включая baseline, проверить исходную форму {location,data} до отправки по RPC. Полное location равно ctx.location, включая project. Сохранить полные исходные записи и сравнивать без потери дополнительных ключей. Для новых Info требовать точное совпадение с заданными. Допустим deepStrictEqual из node:assert. Отдельно проверить журнал каждого dispose. Первое снятие A добавляет ровно ["B"], первое снятие B и повторные снятия ничего не добавляют. Сохранить отдельные проверки явных reload.
Дополнительно сверить packages/core/src/plugin/host.ts, state.ts и plugin.ts. При совпадении изменений не требуется.
