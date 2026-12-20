# E6-A1 · A09 · implementation v1.1

Только `M5.09.r.agent.reload.transform-order`. В этой итерации выполнить только текущую строку.

## A09

Promise reload возвращает undefined. После регистрации активный callback вызывается снова, полный результат list не меняется. После dispose повторный reload сохраняет счётчик и список.

Проверять только ctx.agent плагина Promise V2, отдельно от редактора. В текущем каталоге get({agentID}) и list() дают {location,data}. Возвращается один Agent.Info или массив. Для чтения добавить через публичный transform синхронное editor.update("sc-agent", agent => { agent.description = "SC seeded agent" }). При запросе с текущим расположением проверить каталог и значение. У get и list отсутствует дополнительное требование порядка. reload() завершается без значения. Для повторного применения использовать transform без изменения состояния со счётчиком вызовов. У регистрации Promise вызывается dispose(), у Effect выполняется эффект dispose. Эти три метода не создают собственную область действия или финализатор. Наблюдаемый финализатор принадлежит плагину.

Публичный CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST. Запросы JSONL {id,op,...}, ответы {id,ok:true,result} или {id,ok:false,error:{code,message}}. instance.open с mode, абсолютным directory и plugins:[absolute-plugin] даёт {instance}. Для rpc.call задать instance,rpcID,method,input,timeoutMs. Завершить instance.dispose и close, дождаться EOF и успешного выхода. Сохранять изоляцию M4. Проверяется вызов метода в плагине, один только agents.list не подходит.

Продукт /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree. Только при подтверждённом пробеле править продуктовый rust/bridge-host/{main,sdk}.ts или rust/cli/src/ при необходимости транспорта. Не создавать проверочных API, не менять код эталона, файлы тестов, счётчики или задания. Сборку и проверки выполняет координатор.

Эталон 2.3.2, 0cb1d0f04eade50562487292f53f5146cb07734d. См. packages/core/src/plugin/{host,promise}.ts, agent.ts, state.ts и объявления packages/plugin. Общие наблюдения M0.53 runtime50 и runtime36 соответствуют чтению и перезагрузке. Это тесты с внутренним окружением Core. Не выдавать их за новые прогоны или индивидуальные наблюдения отказов. Использовать текущий публичный путь V2 без изменения плагина при загрузке. Существующее поведение оставить, если оно удовлетворяет критериям.
