# E6-A7 A63 v1.1 · M5.10.r.skill.transform.scope

A63-R1–R2. Только effect. Две регистрации A,B с разными навыками по примеру A53. До регистрации сохранить исходный ответ. Перед каждым reload очистить журнал. Ожидать [A,B], после снятия B [A], после снятия A []. Проверить undefined, полные списки, исходный порядок и отсутствие вызовов при чтении. Дважды снять B. До снятия постоянных регистраций проверить временный навык внутри Effect.scoped. После нормального выхода исчезает без явного dispose, постоянный навык и RPC действуют.
Операции yield* ctx.skill.list(), yield* ctx.skill.transform(syncCallback), yield* ctx.skill.reload(), yield* registration.dispose. Полный ответ {location,data}, reload возвращает undefined. A63-R3. Владелец здорового RPC активен до закрытия, один маркер после, EOF и выход 0.

Зависимость M5.10.r000.

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts:291,439–447,632,722–732,819–832 и main.ts:411–412. Плагинный контекст получает домен навыков SDK. Отдельная операция skills.list возвращает сокращённые записи вне задания.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/skill.ts:26–34, protocol/src/groups/skill.ts:9–12, plugin/src/{promise,effect}/skill.ts:6–17, plugin/src/promise/adapter.ts:503–507, core/src/plugin/host.ts:484–497, core/src/skill.ts:122–175, core/src/state.ts:191–270, core/src/plugin.ts:65–75, core/test/skill.test.ts:122–154.
- Н — specs/evidence/rust-m0r2-plugin-success/domain-v232/{qualification.json,runtime36/result.json#/gates/0,fixture34.ts.gz:176–200,444–468}. Приняты чтение, повторное применение и снятие в обоих режимах. Сбой навыка этим наблюдением не подтверждён.
Только при подтверждённом расхождении разрешена коррекция rust/bridge-host/sdk.ts и необходимая адаптация rust/bridge-host/main.ts. Не менять Core, Original, тесты, документы. При совпадении изменений продукта не требуется. Координатор проверяет CLI, изоляцию M4, типы, Cargo и регрессии.

Для list и reload область владельца SC.PLUGIN. Для transform SC.TRANSFORM, см. наблюдения 6-012.agent.transform.scope/original-02. Для сбоя Promise см. A54, Effect с A60 см. A56.

Уточнение A63. Сохранить журнал непосредственно перед вторым dispose B, сравнить с журналом сразу после него без промежуточного сброса. Журнал и список неизменны. Затем отдельный reload даёт [A].
Дополнительно сверить packages/core/src/state.ts:191–213,222–269 и skill.ts:122–152,173–175.
