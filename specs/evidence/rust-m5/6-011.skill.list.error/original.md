# A54 · Наблюдение Promise

M0.53 подтверждает снятие навыков и очистку реестра раздельно. До запуска в задании v1.1 зафиксирован вопрос о снятии RPC и числе вызовов cleanup владельца после сбоя skill.transform.

Использован checkout ec718a9f9ea590753fd6c88721eff165a9c8a7b7 с Effect 4.1.0. Сравнение с 0cb1d0f04eade50562487292f53f5146cb07734d через git diff --exit-code для packages/core/src/{skill,state,plugin,rpc,plugin/host,plugin/promise}.ts, packages/plugin/src/promise/adapter.ts и packages/core/test/plugin/fixture.ts различий не показало. Это наблюдение в указанном окружении. Rust проверен отдельно с Effect 4.0.0-rc.112.

Тест original-skill-failure.test.ts из продуктового коммита в акте скопирован через stage.py во временную папку, байты сверены cmp. Запуск из packages/core через bun test с --timeout 30000, env -i, отдельными HOME, TMPDIR и XDG, unshare -Urnpf --mount-proc с loopback. Предел процесса 180 секунд. Временный профиль удалён.

На первой попытке после failed первый ping ответил pong. Статус сам по себе не подтверждает окончание очистки. Вторая попытка с ожиданием до 5 секунд подтвердила rpc.unavailable, однократное завершение владельца и сохранение соседнего плагина. В журнале 24 проверки и один тест без ошибок.
