# 4-031 / M3.11.r02 v1.0

Обычный native HTTP serve в /home/btnt51/ai/opencode/rust/target/continuation-worktree; один сервер с manifest A/B на каждый из двух профилей (promise, effect). Один и тот же абсолютный путь к локальному alpha plugin используется в обоих каталогах. Beta — другой фиксированный module path в A.

PI-R01/02. Запустить последовательно A1/alpha, B1/alpha, A1/alpha, A2/alpha, A3/beta, A1/alpha. Перед последним prompt повторно создать A1 с beta. Ожидаемые счётчики активации 1,1,2,3,1,4. A1 и A2 используют один setup, B1 и A3 — собственные. После каждого prompt проверять session.awaitIdle, session.history, completed execution, точную квитанцию, request/session/item IDs согласно штатной форме ответа.

PI-R03/04. Только Session create/prompt через POST /experimental/m2/command одного сервера с Bearer token 32–128 допустимых символов. Существующий default/override работает. Выход за рамки задачи — move, dispose, сохранение счётчиков при restart, выбор workspace/host. Для сохранения совместимости дополнительно выполнить test_m1c_bridge.BridgeM1CTest.test_promise_and_effect_reentry_is_instance_scoped_and_reload_retains_state и test_m3d_recovery.M3DRecoveryTests.test_promise_cli_default_and_effect_session_override_dispatch_public_retry_hooks.

Эталон — M0.55.r01/r02 в specs/rust-m0-55-r0{1,2}-instance-{selection,cache}-qualification.json (2.3.2). Сохранённая Session selection и Location вместе определяют выбор; реальная model.request проходит через выбранный instance. Производственная реализация уже имеется. При выявленном публичном дефекте возможны rust/cli/src/{agent.rs,agent/execution.rs,agent/logical.rs} и по необходимости rust/bridge-host/{main.ts,sdk.ts}.
