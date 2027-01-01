# E6-D12 D115 v1.0 · M5.10.r.experimental.generate.decisions.scope

Рабочее дерево rust/target/seq-refactor-worktree. Дельта к specs/rust-m5-model-context-d113-tester-v1.0.md. Наследовать контракт и изоляцию, заменить сценарий.

D115-R1. Plugin,Rpc из @opencode/plugin/effect, mode effect, формат D113. R2. Effect.scoped с преобразованием mapped, после штатного выхода проверить каталог и m до двойного yield* registration.dispose, затем повторный успех. R3. Единственный внутренний маркер, владелец жив до instance.dispose.

Сначала план, без запусков. Только rust/e2e/tests/model-context/d115*.ts, test_d115.py. Разрешены публичные тесты, driver, finalizer_markers. Продукт и зависимости не читать. CLI и driver как D109, координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d115.py' -v и проверяет типы.
