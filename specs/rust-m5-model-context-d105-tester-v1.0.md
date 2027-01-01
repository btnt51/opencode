# E6-D12 D105 v1.0 · M5.09.r.experimental.generate.text.transform-order

Наследовать R1–R3 из specs/rust-m5-model-context-d101-tester-v1.1.md со всеми предыдущими дельтами. Заменить ID, пути и целевой вызов на ctx.experimental.generate.text.
D105-R1. Обязательный ctx.experimental.generate.text({prompt,model?:{providerID,id,variant?}}) возвращает ровно {text}. Сохранить публичные импорты предшественника.
D105-R2. Проверить стандартную и явную модель, modelID mapped внутри преобразования и исходный m после снятия. Сопоставить журнал локальной модели и ответы.
D105-R3. Сохранить проверки очистки и EOF, один маркер владельца при закрытии экземпляра. D107 штатное закрытие области, D108 ошибка и прерывание по отдельности. M4, без внешнего трафика.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d105*.ts, test_d105.py. Разрешены принятые публичные тесты, driver и finalizer_markers. Не читать продукт и зависимости. CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL instance.open, rpc.call, instance.dispose, close. Только координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d105.py' -v и проверяет типы.
