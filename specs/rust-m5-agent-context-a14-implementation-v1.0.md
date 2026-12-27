# A14 · M5.09.r.agent.transform.error · implementation v1.0

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-011 /tasks/6

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

A14-1. Два Promise-плагина. Проверить начальные записи и RPC обоих. Включить в одном исключение с уникальным текстом после частичного изменения агента в callback. Здоровый вызывает reload, получает void. В ctx.plugin.list().data у виновника state.status failed и state.error содержит сообщение и agent.transform. Его RPC недоступен, прежний и частичный вклады исчезли. Здоровые записи и RPC сохранены.
A14-2. Маркер сбойного владельца один раз, не повторяется после reload и закрытия. Здоровый закрывается один раз только в конце. Разрешено повторно использовать принятый сценарий A10 с его fixtures при полном совпадении.
