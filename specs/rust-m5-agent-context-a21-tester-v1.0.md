# A21 · M5.09.r.editor.agent.get.transform-order · tester v1.0

Сначала вернуть план. Только новые test_a21.py и a21*.ts в rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/. Разрешены публичные примеры и помощники тестов этого каталога. Не читать реализацию и зависимости. Координатор запускает из продуктового rust/e2e python3 -m unittest discover -s tests/agent-context -p test_a21.py -v с driver.settings() и изолированным профилем. Настоящие плагины через Bridge, instance.open, rpc.call, instance.dispose, close, EOF, успешный выход и ограниченное ожидание. Plugin, Rpc из @opencode/plugin либо @opencode/plugin/effect, средства Effect из effect.

В ctx.agent.transform callback синхронный, возвращает void. editor.update(id,fn), remove(id), default(id), get(id), list() синхронны. Передавать снимки значений из callback, отличать undefined от null. Контроль через ctx.agent.list() и get({agentID}), ответы {location,data}.

A21. Promise A проверяет отсутствующий ID строго undefined, создаёт primary с описанием A и читает id, mode, description. B читает A и меняет на B. После очистки журнала reload даёт A,B. После await registrationB.dispose() возвращается A, при reload работает только A. После remove чтение даёт undefined.
