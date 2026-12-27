# A36 · M5.10.r.editor.agent.remove.finalizer · tester v1.0

Режим строки — Effect. Для тестовых ID использовать префикс a36-, кроме штатного build.

Сначала план. Только новые test_a36.py и a36*.ts в rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/, публичные примеры и помощники тестов каталога. Не читать реализацию и зависимости. Координатор запускает из продуктового rust/e2e команду python3 -m unittest discover -s tests/agent-context -p test_a36.py -v с driver.settings() и изолированным профилем Linux ARM64, проверяет типы bun check. Настоящие плагины, временный каталог, ограниченные ожидания.

Bridge вызывает opencode-rust bridge --bun <bun> --host <host>, JSONL instance.open(mode=promise|effect,directory,plugins), rpc.call(instance,rpcID,method,input={},timeoutMs=10000), instance.dispose(instance), close, EOF, выход 0. Plugin,Rpc из @opencode/plugin либо @opencode/plugin/effect, Agent из @opencode/schema/agent, Effect из effect. Строгие типы без подавлений. Effect agentID и подмена id через Agent.ID.make(id). Сужать unknown, канал ошибок Plugin.effect и RPC без объявленных ошибок never. Неожиданный отказ проваливает сценарий.

В синхронном callback ctx.agent.transform методы update(id,fn) и remove(id) возвращают строго undefined. Снимать значения editor.get(id)/list() в момент операции. После callback сверять ctx.agent.get({agentID})/list() с {location,data}. Отсутствие внутри строго undefined, снаружи точная ошибка Agent not found: <id> и отсутствие в списке. Видимые primary z,m,a идут у редактора по вставке, после editor.default("m") публично первым m. Сравнивать неизменность всех посторонних записей в наблюдаемых снимках.

Удалить выбранного, повторить и удалить неизвестного. Остальные и их порядок сохраняются, при доступном build он первый. Восстановление возвращает исходный выбор.

Временная регистрация Effect видна после callback. Автоматический выход без dispose восстанавливает исходное состояние сразу и после reload. Заново вызывается лишь постоянный callback. RPC работает. Один контрольный маркер области, один владельца при закрытии, без повторов. У редактора отдельного финализатора нет. Две области, ошибка точно A36 scope failure и прерывание ожидающей fiber после подтверждения эффекта. Передать сбой подготовки сразу, дождаться завершения fiber.

A36. Удаление и восстановление в обеих областях.
