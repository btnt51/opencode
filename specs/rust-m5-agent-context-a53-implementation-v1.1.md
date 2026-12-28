# E6-A7 A53 v1.1 · M5.09.r.skill.list.transform-order · Promise V2

Сохранить ответ ctx.skill.list() с location.directory открытого каталога и упорядоченным массивом data. В синхронном callback ctx.skill.transform добавить через editor.add запись {id:"dc-skill",name:"DC Skill",path:"/tmp/dc-skill/SKILL.md",content:"fixture content"}.
A53-R1. Два чтения показывают одну точную запись после исходных без обязательных description и autoinvoke. Чтения сами не повторяют callback.
A53-R2. await ctx.skill.reload() даёт undefined, повторяет callback, чтение сохраняет состав и порядок без дубликата. После await registration.dispose() и reload исходный список восстановлен, снятый callback больше не вызывается. Не фиксировать число вызовов при запуске.
A53-R3. Снятие регистрации не завершает владельца. Один маркер финализации владельца после закрытия, EOF и успешный выход CLI.

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts:291,439–447,632,722–732,819–832 и main.ts:411–412. Плагинный контекст получает домен навыков SDK. Отдельная операция skills.list возвращает сокращённые записи вне задания.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/skill.ts:26–34, protocol/src/groups/skill.ts:9–12, plugin/src/{promise,effect}/skill.ts:6–17, plugin/src/promise/adapter.ts:503–507, core/src/plugin/host.ts:484–497, core/src/skill.ts:122–175, core/src/state.ts:191–270, core/src/plugin.ts:65–75, core/test/skill.test.ts:122–154.
- Н — specs/evidence/rust-m0r2-plugin-success/domain-v232/{qualification.json,runtime36/result.json#/gates/0,fixture34.ts.gz:176–200,444–468}. Приняты чтение, повторное применение и снятие в обоих режимах. Сбой навыка этим наблюдением не подтверждён.
Только при подтверждённом расхождении разрешена коррекция rust/bridge-host/sdk.ts и необходимая адаптация rust/bridge-host/main.ts. Не менять Core, Original, тесты, документы. При совпадении изменений продукта не требуется. Координатор проверяет CLI, изоляцию M4, типы, Cargo и регрессии.

Уточнение A53. В исходном, преобразованном, повторно загруженном и восстановленном списках ровно один элемент с id="zz-control", полное значение равно ожидаемому.
Дополнительно сверить packages/core/src/state.ts:191–213,222–269 и skill.ts:122–152,173–175.
