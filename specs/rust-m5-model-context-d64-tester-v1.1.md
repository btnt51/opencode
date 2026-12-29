# E6-D7 D64 v1.1 · M5.10.r.model.transform.finalizer

ctx.model.transform(callback) принимает синхронный callback. Методы редактора синхронны и используются только внутри callback. Сохранить исходный каталог. После стабилизации проверять полные ctx.model.list() и ctx.model.list({types:["image"]}) до RPC. Effect возвращает Effect<Registration,never,Scope.Scope>, снятие yield* registration.dispose. Ответы {location:ctx.location,data} с собственными ключами compatibility,settings,headers,body,package даже при undefined.

D64-R1. Изолированный доступный X с chat z и image i. A через editor.update(X,z,...) меняет имя z на A. B видит A и задаёт B, C наблюдает через editor.get. Исходные данные провайдера и i неизменны.

D64-R2. A меняет z на A, B на B, C проверяет результат целевым методом. Явный reload даёт undefined и ABC. Два чтения видят B без повторов. B внутри Effect.scoped, A и C снаружи. Два независимых процесса по D52. После ABC и двух чтений завершить область Effect.fail(expectedError) либо прервать ожидающую fiber после Deferred и проверки её незавершённости. Проверить единственный Fail с исходной ошибкой либо Cause.hasInterruptsOnly. Автоматическое снятие B даёт ровно AC, A и один маркер области. Следующий reload AC, снятие C даёт A, снятие A возвращает z, снятие провайдера восстанавливает baseline.

D64-R3. Нет ранних маркеров. Каждый владелец закрывается один раз к завершению instance.dispose, EOF и exit 0. У чтения нет самостоятельного финализатора. Маркер области отсутствует внутри и остаётся единственным до EOF.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d64*.ts и test_d64.py. Разрешены принятые публичные тесты model-context, driver и finalizer_markers из tests/agent-context. Plugin,Rpc из @opencode/plugin либо /effect, Provider,Model из @opencode/schema/provider и /model, Schema,Effect,Scope,Fiber,Deferred,Cause,Exit из effect. Не читать продукт и зависимости.
CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL instance.open с mode effect, rpc.call 5000 мс, instance.dispose, close. M4 без сети и секретов. Только координатор запускает из продуктового rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d64.py' -v и проверяет типы.

D64-R3. До bridge.dispose(instance) маркер активного владельца отсутствует. Сразу после возврата проверить assert_single_marker(self, marker) без ожидания, повторов или промежуточного RPC. После bridge.close() повторить проверку, подтвердить EOF и exit 0. Для Effect маркер области проверять непосредственно после завершения области. Для D62/D66/D70 допускается ограниченное ожидание отключения виновника до instance.dispose, затем оба маркера проверяются сразу после возврата и после закрытия.
