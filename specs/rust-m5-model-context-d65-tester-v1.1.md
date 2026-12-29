# E6-D7 D65 v1.1 · M5.09.r.editor.model.get.transform-order

ctx.model.transform(callback) принимает синхронный callback. Методы редактора синхронны и используются только внутри callback. Сохранить исходный каталог. После стабилизации проверять полные ctx.model.list() и ctx.model.list({types:["image"]}) до RPC. Promise возвращает Promise<Registration>, снятие await registration.dispose(). Ответы {location:{directory:ctx.location.directory},data} без undefined.

D65-R1. editor.get(providerID:string,modelID:string): Types.DeepMutable<Model.Info>|undefined. В доступном X проверить полные исходные z, image i и disabled d до наследования настроек. У неизвестного ID, провайдера и недоступного Y дважды undefined без создания. Повторный get и элемент list идентичны в одном применении. Изменить имя z через полученную запись, проверить через get и следующий callback. После удаления i получить undefined, после снятия удаляющего callback вернуть i. Сохранить неизменными входные модели провайдера.

D65-R2. A меняет z на A, B на B и удаляет i, C проверяет результат целевым методом. Явный reload даёт undefined и ABC. Два чтения видят B без повторов. Снятие B даёт ровно AC и A, повтор без изменений. Следующий reload AC, снятие C даёт A, снятие A возвращает z, снятие провайдера восстанавливает baseline.

D65-R3. Нет ранних маркеров. Каждый владелец закрывается один раз к завершению instance.dispose, EOF и exit 0. У чтения нет самостоятельного финализатора.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d65*.ts и test_d65.py. Разрешены принятые публичные тесты model-context, driver и finalizer_markers из tests/agent-context. Plugin,Rpc из @opencode/plugin либо /effect, Provider,Model из @opencode/schema/provider и /model, Schema,Effect,Scope,Fiber,Deferred,Cause,Exit из effect. Не читать продукт и зависимости.
CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL instance.open с mode promise, rpc.call 5000 мс, instance.dispose, close. M4 без сети и секретов. Только координатор запускает из продуктового rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d65.py' -v и проверяет типы.

D65-R3. До bridge.dispose(instance) маркер активного владельца отсутствует. Сразу после возврата проверить assert_single_marker(self, marker) без ожидания, повторов или промежуточного RPC. После bridge.close() повторить проверку, подтвердить EOF и exit 0. Для Effect маркер области проверять непосредственно после завершения области. Для D62/D66/D70 допускается ограниченное ожидание отключения виновника до instance.dispose, затем оба маркера проверяются сразу после возврата и после закрытия.
