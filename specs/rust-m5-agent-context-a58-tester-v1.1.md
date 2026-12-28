# E6-A7 A58 v1.1 · M5.09.r.skill.reload.error

A58-R1–R2. Только promise. Сначала успешный reload. До сбоя два успешных чтения, маркеров нет. Затем сценарий A54-R1–R3. После failed ждать снятия RPC до 5 секунд, допуская промежуточный успешный ping.
Операции await ctx.skill.list(), await ctx.skill.transform(syncCallback), await ctx.skill.reload(), await registration.dispose(). Полный ответ {location,data}, reload возвращает undefined. A58-R3. Владелец здорового RPC активен до закрытия, один маркер после, EOF и выход 0.
 Два плагина с разными навыками и RPC. До сбоя проверить обе записи и RPC. Вторая регистрация виновника по сигналу добавляет частичный навык и бросает исключение. Проверить факт вставки.
A58-R2. Здоровый вызывает await ctx.skill.reload(), получает undefined. У виновника state.status="failed", state.error="Plugin disabled after skill.transform failed. Check server logs for details.". После отключения RPC виновника недоступен, Original возвращает type="rpc.unavailable", Rust CLI — CALL_FAILED. Здоровый RPC доступен. Два чтения без обоих вкладов виновника, остальные записи сохранены. Повторный reload меняет content здоровой записи на "second" без дубликата.
A58-R3. До закрытия счётчики cleanup виновника и здорового равны 1 и 0, после закрытия 1 и 1.

Сначала план. Только публичные тестовые примеры A38–48, A53, A54, driver.settings, Bridge, finalizer_markers. Не читать продукт и зависимости. Skill из @opencode/schema/skill, Location из @opencode/schema/location, Schema из effect. Для полной записи Schema.decodeUnknownSync(Skill.Info), для списка Location.response(Schema.Array(Skill.Info)). Plugin,Rpc из @opencode/plugin.
Запись только rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/test_a58.py и новые a58*.ts рядом. Можно использовать ранее принятые публичные фикстуры. CLI opencode-rust bridge --bun ABS --host ABS, JSONL instance.open(directory,mode="promise",plugins=[ABS]), rpc.call(instance,rpcID,method,input={},timeoutMs=10000), instance.dispose(instance), close. Координатор запускает из rust/e2e python3 -m unittest discover -s tests/agent-context -p test_a58.py -v и проверку типов Bun.

Уточнение A58. Снять счётчик активного обработчика непосредственно перед первым успешным reload и после него. Приращение ровно 1. Чтения счётчик не меняют. Сохранить проверки сбоя по обновлённому A54 или A56, включая раннее чтение сразу после возврата reload.
Сначала план. Разрешены прежние тестовые файлы строки и используемые ею публичные фикстуры навыков.
