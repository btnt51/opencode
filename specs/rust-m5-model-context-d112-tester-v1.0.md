# E6-D12 D112 v1.0 · M5.10.r.experimental.generate.image.finalizer

Дельта к specs/rust-m5-model-context-d111-tester-v1.0.md. Сохранить общий контракт, изоляцию M4, проверку RPC, журнала, EOF, exit 0 и маркера владельца. Сценарий заменить следующим.

D112-R1/R2/R3. Повторить D111 отдельно для исходной ошибки Effect.fail и прерывания дочернего fiber после подтверждённой успешной генерации mapped, когда fiber ожидает. Проверить соответственно единственную заданную ошибку и только прерывание. В обоих случаях однократное закрытие области, восстановление m, двойной dispose, успешный повтор, однократное закрытие владельца.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d112*.ts, test_d112.py. Разрешены принятые публичные тесты, driver, finalizer_markers. Без чтения продукта и зависимостей, без запусков. Координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d112.py' -v и проверяет типы.
