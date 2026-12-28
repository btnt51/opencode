# E6-A7 A61 v1.1 · M5.09.r.skill.transform.transform-order

A61-R1–R2. Только promise. Две регистрации A,B с разными навыками по примеру A53. До регистрации сохранить исходный ответ. Перед каждым reload очистить журнал. Ожидать [A,B], после снятия B [A], после снятия A []. Проверить undefined, полные списки, исходный порядок и отсутствие вызовов при чтении. Дважды снять B.
Операции await ctx.skill.list(), await ctx.skill.transform(syncCallback), await ctx.skill.reload(), await registration.dispose(). Полный ответ {location,data}, reload возвращает undefined. A61-R3. Владелец здорового RPC активен до закрытия, один маркер после, EOF и выход 0.

Сначала план. Только публичные тестовые примеры A38–48, A53, A54, driver.settings, Bridge, finalizer_markers. Не читать продукт и зависимости. Skill из @opencode/schema/skill, Location из @opencode/schema/location, Schema из effect. Для полной записи Schema.decodeUnknownSync(Skill.Info), для списка Location.response(Schema.Array(Skill.Info)). Plugin,Rpc из @opencode/plugin.
Запись только rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/test_a61.py и новые a61*.ts рядом. Можно использовать ранее принятые публичные фикстуры. CLI opencode-rust bridge --bun ABS --host ABS, JSONL instance.open(directory,mode="promise",plugins=[ABS]), rpc.call(instance,rpcID,method,input={},timeoutMs=10000), instance.dispose(instance), close. Координатор запускает из rust/e2e python3 -m unittest discover -s tests/agent-context -p test_a61.py -v и проверку типов Bun.

Уточнение A61. Сохранить журнал непосредственно перед вторым dispose B, сравнить с журналом сразу после него без промежуточного сброса. Журнал и список неизменны. Затем отдельный reload даёт [A].
Сначала план. Разрешены прежние тестовые файлы строки и используемые ею публичные фикстуры навыков.
