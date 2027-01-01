# E6-D12 D116 v1.0 · M5.10.r.experimental.generate.decisions.finalizer

Рабочее дерево rust/target/seq-refactor-worktree. Дельта к specs/rust-m5-model-context-d115-tester-v1.0.md. Наследовать контракт и изоляцию, заменить сценарий.

D116-R1–R3. D115 отдельно для Effect.fail и прерывания ожидающего дочернего fiber после подтверждённого успеха mapped. Проверить единственную исходную ошибку либо только прерывание, восстановление m, двойной dispose, повторный успех и однократные финализаторы.

Сначала план, без запусков. Только rust/e2e/tests/model-context/d116*.ts, test_d116.py. Разрешены публичные тесты, driver, finalizer_markers. Продукт и зависимости не читать. CLI и driver как D109, координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d116.py' -v и проверяет типы.
