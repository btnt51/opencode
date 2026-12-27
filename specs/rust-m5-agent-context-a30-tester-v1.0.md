# A30 · M5.09.r.editor.agent.update.error · tester v1.0

Режим строки — Promise. Для тестовых ID использовать префикс a30-, кроме штатного build.

Сначала план. Только новые test_a30.py и a30*.ts в rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/, публичные примеры и помощники тестов каталога. Не читать реализацию и зависимости. Координатор запускает из продуктового rust/e2e команду python3 -m unittest discover -s tests/agent-context -p test_a30.py -v с driver.settings() и изолированным профилем Linux ARM64, проверяет типы bun check. Настоящие плагины, временный каталог, ограниченные ожидания.

Bridge вызывает opencode-rust bridge --bun <bun> --host <host>, JSONL instance.open(mode=promise|effect,directory,plugins), rpc.call(instance,rpcID,method,input={},timeoutMs=10000), instance.dispose(instance), close, EOF, выход 0. Plugin,Rpc из @opencode/plugin либо @opencode/plugin/effect, Agent из @opencode/schema/agent, Effect из effect. Строгие типы без подавлений. Effect agentID и подмена id через Agent.ID.make(id). Сужать unknown, канал ошибок Plugin.effect и RPC без объявленных ошибок never. Неожиданный отказ проваливает сценарий.

В синхронном callback ctx.agent.transform методы update(id,fn) и remove(id) возвращают строго undefined. Снимать значения editor.get(id)/list() в момент операции. После callback сверять ctx.agent.get({agentID})/list() с {location,data}. Отсутствие внутри строго undefined, снаружи точная ошибка Agent not found: <id> и отсутствие в списке. Видимые primary z,m,a идут у редактора по вставке, после editor.default("m") публично первым m. Сравнивать неизменность всех посторонних записей в наблюдаемых снимках.

Новая запись доступна внутри fn. Исходные id=name=ключ, mode=primary, hidden=false, request содержит пустые settings,headers,body. permissions по порядку (action,resource,effect) равны (*,*,allow), (read,*.env,ask), (read,*.env.*,ask), (read,*.env.example,allow). После изменения описания и подмены id сохраняются ключ, нетронутые поля и позиция, ложного ID нет.

Два работающих Promise-плагина. Сбой при повторном callback. Оба reload здорового дают void, доказывать каждый новый вызов и доступность RPC. В ctx.plugin.list().data виновник state.status=failed, state.error точно Plugin disabled after agent.transform failed. Check server logs for details., state.ref по ^err_[0-9a-f]{8}$, его RPC CALL_FAILED. Прежний и частичный вклады исчезают, здоровый восстановлен. Очистка виновника однократно, здорового лишь при закрытии однократно.

A30. После частичной правки fn бросает ошибку, поймать синхронно тот же объект и пробросить.
