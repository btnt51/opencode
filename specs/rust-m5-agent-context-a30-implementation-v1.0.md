# A30 · M5.09.r.editor.agent.update.error · implementation v1.0

Режим строки — Promise. Для тестовых ID использовать префикс a30-, кроме штатного build.

Только продукт rust/target/seq-refactor-worktree, ветка epic-six. Исправлять подтверждённое расхождение в rust/bridge-host/{main,sdk}.ts или необходимом транспорте rust/cli/src/. При соответствии оставить код без изменений. Исключить изменение тестов, эталона, SDK, актов, счётчика, других методов и тестовые API. Проверки проводит координатор. Перечень 6-011 /tasks/26. Зависимость M5.09.r000.

К по 2.3.2 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/agent.ts 53–90, state.ts 191–269, plugin.ts 63–72,200–253, plugin/host.ts 149, packages/schema/src/agent.ts 39–52, packages/plugin/src/{promise,effect}/agent.ts. Файлы совпадают с ревизией перечней ec718a9f9ea590753fd6c88721eff165a9c8a7b7. Н по M0.53 runtime50/65, registry-17, replacement и failure-persistence, 6-012.agent.transform.scope/{binding-02.json,original-02/result.json}, A21–28 v1.1 для общих механизмов. Новый Original не нужен.

В синхронном callback ctx.agent.transform методы update(id,fn) и remove(id) возвращают строго undefined. Снимать значения editor.get(id)/list() в момент операции. После callback сверять ctx.agent.get({agentID})/list() с {location,data}. Отсутствие внутри строго undefined, снаружи точная ошибка Agent not found: <id> и отсутствие в списке. Видимые primary z,m,a идут у редактора по вставке, после editor.default("m") публично первым m. Сравнивать неизменность всех посторонних записей в наблюдаемых снимках.

Новая запись доступна внутри fn. Исходные id=name=ключ, mode=primary, hidden=false, request содержит пустые settings,headers,body. permissions по порядку (action,resource,effect) равны (*,*,allow), (read,*.env,ask), (read,*.env.*,ask), (read,*.env.example,allow). После изменения описания и подмены id сохраняются ключ, нетронутые поля и позиция, ложного ID нет.

Два работающих Promise-плагина. Сбой при повторном callback. Оба reload здорового дают void, доказывать каждый новый вызов и доступность RPC. В ctx.plugin.list().data виновник state.status=failed, state.error точно Plugin disabled after agent.transform failed. Check server logs for details., state.ref по ^err_[0-9a-f]{8}$, его RPC CALL_FAILED. Прежний и частичный вклады исчезают, здоровый восстановлен. Очистка виновника однократно, здорового лишь при закрытии однократно.

A30. После частичной правки fn бросает ошибку, поймать синхронно тот же объект и пробросить.
