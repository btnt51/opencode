# A16 · M5.10.r.agent.transform.finalizer · implementation v1.0

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-012 /tasks/6

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

A16-1. В отдельной области Effect проверить видимость временного агента после регистрации, затем завершить область ошибкой 'A16 scope failure', перехватить с исходным текстом. Вклад удалён.
A16-2. Отдельно прервать ожидающую fiber после подтверждения видимости временной регистрации, дождаться завершения. В обоих случаях регистрация удалена, reload не вызывает её callback. Собственный финализатор области ровно один раз даже после закрытия плагина. Постоянный агент и RPC работают.
