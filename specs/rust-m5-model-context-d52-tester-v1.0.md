# E6-D6 D52 v1.0 · M5.10.r.model.list.finalizer

D52-R1. Сохранить матрицу D51 v1.1, полные ответы Effect и наследование compatibility.
D52-R2. Два независимых процесса. После ABC и двух чтений B завершить область через Effect.fail(expectedError) либо прервать ожидающую fiber. В первом случае проверить Exit.isFailure, ровно одну причину в exit.cause.reasons, Cause.isFailReason(reason) и reason.error === expectedError. Во втором через Deferred дождаться готовности, подтвердить незавершённость fiber, имя B и отсутствие маркера, затем прервать и дождаться Exit.isFailure с Cause.hasInterruptsOnly. В обоих случаях автоматическое снятие B даёт ровно AC и имя A. Сохранить остальные проверки восстановления D51.
D52-R3. Маркер области ровно один сразу после завершения и до EOF. Владелец жив до instance.dispose, затем один маркер. Нет собственного финализатора метода. Ошибка и прерывание относятся к области после успешного вызова.

Разрешены публичные D51 и D48, D51 tester v1.1. Сохранить импорты и CLI D51.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d52*.ts и test_d52.py. Доступны публичные принятые тесты model-context, driver и finalizer_markers из tests/agent-context. Plugin,Rpc из @opencode/plugin либо /effect, Provider,Model из @opencode/schema/provider и /model, Schema,SchemaIssue,Effect,Fiber,Deferred,Cause,Exit из effect. Не читать продукт и зависимости. CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL instance.open, rpc.call 5000 мс, instance.dispose, close. M4 без сети и секретов. Только координатор запускает из продуктового rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d52.py' -v и проверяет типы.
