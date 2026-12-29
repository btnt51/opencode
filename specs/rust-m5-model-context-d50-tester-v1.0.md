# E6-D6 D50 v1.0 · M5.09.r.model.list.error

D50-R1. В Promise-плагине ctx.model.list отклоняет {types:["chat",42]} исходным SchemaError, _tag:"SchemaError", диагностикой по ["types",1]. Отдельно types:null даёт путь ["types"]. Не заменять пустым списком или ошибкой RPC.
D50-R2. Изолированный каталог активного провайдера с chat и image, наблюдаемое изменение имени через ctx.model.transform. Проверить полный ответ {location:{directory:ctx.location.directory},data:[…]} до отказов и сразу после каждого. Фильтр ["image"] возвращает image, ["unknown"] — пустой список. Оба отказа и чтения не повторяют callbacks.
D50-R3. Снятие регистраций восстанавливает каталог. До instance.dispose нет маркера владельца, после ровно один, EOF и exit 0.

Передать через Reflect.apply. Для каждого assert.rejects проверяет Schema.isSchemaError(error), _tag === "SchemaError", непустую диагностику и путь среди SchemaIssue.makeFormatterStandardSchemaV1()(error.issue).issues. Не закреплять формат полного текста.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d50*.ts и test_d50.py. Доступны публичные принятые тесты model-context, driver и finalizer_markers из tests/agent-context. Plugin,Rpc из @opencode/plugin либо /effect, Provider,Model из @opencode/schema/provider и /model, Schema,SchemaIssue,Effect,Fiber,Deferred,Cause,Exit из effect. Не читать продукт и зависимости. CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL instance.open, rpc.call 5000 мс, instance.dispose, close. M4 без сети и секретов. Только координатор запускает из продуктового rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d50.py' -v и проверяет типы.
