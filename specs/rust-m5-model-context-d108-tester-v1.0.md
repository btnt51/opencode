# E6-D12 D108 v1.0 · M5.10.r.experimental.generate.text.finalizer

Наследовать R1–R3 из specs/rust-m5-model-context-d104-tester-v1.1.md со всеми предыдущими дельтами. Заменить ID, пути и целевой вызов на ctx.experimental.generate.text.
D108-R1. Обязательный ctx.experimental.generate.text({prompt,model?:{providerID,id,variant?}}) возвращает ровно {text}. Сохранить публичные импорты предшественника.
D108-R2. Проверить стандартную и явную модель, modelID mapped внутри преобразования и исходный m после снятия. Сопоставить журнал локальной модели и ответы.
D108-R3. Сохранить проверки очистки и EOF, один маркер владельца при закрытии экземпляра. D107 штатное закрытие области, D108 ошибка и прерывание по отдельности. M4, без внешнего трафика.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d108*.ts, test_d108.py. Разрешены принятые публичные тесты, driver и finalizer_markers. Не читать продукт и зависимости. CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL instance.open, rpc.call, instance.dispose, close. Только координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d108.py' -v и проверяет типы.
