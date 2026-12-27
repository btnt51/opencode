# A15 · M5.10.r.agent.transform.scope · implementation v1.0

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-012 /tasks/7

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

A15-1. В Effect проверить вклад регистрации после callback и повторного чтения. Выполнить registration.dispose, подтвердить удаление, повторить безопасно.
A15-2. В отдельной нормальной области Effect добавить временного агента через transform. Внутри он виден, после закрытия без ручного снятия отсутствует. Постоянный агент и RPC работают. Маркер плагина до закрытия владельца отсутствует, после него один.
