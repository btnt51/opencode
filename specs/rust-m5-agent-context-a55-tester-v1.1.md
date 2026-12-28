# E6-A7 A55 v1.1 · M5.10.r.skill.list.scope

A55-R1–R2. Только effect. Повторить A53-R1–R2 с контрольным навыком, точной записью, порядком, повторным чтением, reload и снятием. Чтения сами не повторяют callback. После снятия регистрации RPC доступен.
Операции yield* ctx.skill.list(), yield* ctx.skill.transform(syncCallback), yield* ctx.skill.reload(), yield* registration.dispose. Полный ответ {location,data}, reload возвращает undefined. A55-R3. Владелец здорового RPC активен до закрытия, один маркер после, EOF и выход 0.

Сначала план. Только публичные тестовые примеры A38–48, A53, A54, driver.settings, Bridge, finalizer_markers. Не читать продукт и зависимости. Skill из @opencode/schema/skill, Location из @opencode/schema/location, Schema из effect. Для полной записи Schema.decodeUnknownSync(Skill.Info), для списка Location.response(Schema.Array(Skill.Info)). Plugin,Rpc из @opencode/plugin/effect, Effect из effect. Plugin.define({id,effect: (ctx) => Effect.gen(...)}), yield* Effect.addFinalizer(...), yield* ctx.rpc.register(...).
Запись только rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/test_a55.py и новые a55*.ts рядом. Можно использовать ранее принятые публичные фикстуры. CLI opencode-rust bridge --bun ABS --host ABS, JSONL instance.open(directory,mode="effect",plugins=[ABS]), rpc.call(instance,rpcID,method,input={},timeoutMs=10000), instance.dispose(instance), close. Координатор запускает из rust/e2e python3 -m unittest discover -s tests/agent-context -p test_a55.py -v и проверку типов Bun.

Уточнение A55. В исходном, преобразованном, повторно загруженном и восстановленном списках ровно один элемент с id="zz-control", полное значение равно ожидаемому.
Сначала план. Разрешены прежние тестовые файлы строки и используемые ею публичные фикстуры навыков.
