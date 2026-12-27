# A25 · M5.09.r.editor.agent.list.transform-order · tester v1.0

Сначала вернуть план. Только новые test_a25.py и a25*.ts в rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/. Разрешены публичные примеры и помощники тестов этого каталога. Не читать реализацию и зависимости. Координатор запускает из продуктового rust/e2e python3 -m unittest discover -s tests/agent-context -p test_a25.py -v с driver.settings() и изолированным профилем. Настоящие плагины через Bridge, instance.open, rpc.call, instance.dispose, close, EOF, успешный выход и ограниченное ожидание. Plugin, Rpc из @opencode/plugin либо @opencode/plugin/effect, средства Effect из effect.

В ctx.agent.transform callback синхронный, возвращает void. editor.update(id,fn), remove(id), default(id), get(id), list() синхронны. Передавать снимки значений из callback, отличать undefined от null. Контроль через ctx.agent.list() и get({agentID}), ответы {location,data}.

A25. Promise A проверяет массив, создаёт primary x,y, выбирает y. editor.list() содержит x,y в этом порядке, публичный список начинается с y. B видит x,y, меняет описание x без перестановки и удаляет x, остаётся y. После очистки журнала reload даёт A,B, снятие B и reload восстанавливает x,y и только A.
