# A15 · M5.10.r.agent.transform.scope · tester v1.0

План сначала. Только rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/test_a15.py и новые fixtures a15 в этом каталоге. Разрешено использовать публичные проверки, driver.py, markers и плагины этого каталога. Не читать реализацию и зависимости. Тесты запускает координатор из rust/e2e через python3 -m unittest discover -s tests/agent-context -p 'test_a15.py' -v. Предоставлены OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_PLUGIN_ROOT, OPENCODE_TEST_EFFECT_ROOT и изолированные профили.
Проверять через настоящий плагин и CLI bridge, instance.open с mode promise или effect и абсолютными путями, rpc.call, instance.dispose, close, ограниченное ожидание, EOF, успешный выход и очистка. Использовать settings(). Plugin и Rpc из @opencode/plugin для Promise и @opencode/plugin/effect для Effect. Из effect доступны Effect, Schema, средства scope и fiber. Полные ответы через Location.response(Agent.Info) или Location.response(Schema.Array(Agent.Info)) из @opencode/schema/location и @opencode/schema/agent.

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

A15-1. В Effect проверить вклад регистрации после callback и повторного чтения. Выполнить registration.dispose, подтвердить удаление, повторить безопасно.
A15-2. В отдельной нормальной области Effect добавить временного агента через transform. Внутри он виден, после закрытия без ручного снятия отсутствует. Постоянный агент и RPC работают. Маркер плагина до закрытия владельца отсутствует, после него один.
