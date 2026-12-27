# A23 · M5.10.r.editor.agent.get.scope · tester v1.0

Сначала вернуть план. Только новые test_a23.py и a23*.ts в rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/. Разрешены публичные примеры и помощники тестов этого каталога. Не читать реализацию и зависимости. Координатор запускает из продуктового rust/e2e python3 -m unittest discover -s tests/agent-context -p test_a23.py -v с driver.settings() и изолированным профилем. Настоящие плагины через Bridge, instance.open, rpc.call, instance.dispose, close, EOF, успешный выход и ограниченное ожидание. Plugin, Rpc из @opencode/plugin либо @opencode/plugin/effect, средства Effect из effect.

В ctx.agent.transform callback синхронный, возвращает void. editor.update(id,fn), remove(id), default(id), get(id), list() синхронны. Передавать снимки значений из callback, отличать undefined от null. Контроль через ctx.agent.list() и get({agentID}), ответы {location,data}.

A23. Effect. Проверить get отсутствующего, созданного и удалённого ID. Временная регистрация читает постоянного и добавленного агентов. В отдельной нормальной области Effect временный вклад виден после callback. Автоматическое закрытие без ручного dispose удаляет его, reload не возвращает. Постоянная запись и RPC работают, плагин очищается один раз только при закрытии.
