# A20 · M5.10.r.editor.agent.default.finalizer · implementation v1.0

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-012 /tasks/18

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

A20-1. Постоянный Effect transform создаёт видимых primary first и second, выбирает first. В отдельной области выбрать second, проверить первый элемент list, завершить область ошибкой 'A20 scope failure'. Перехватить исходный текст, получить first и один собственный маркер области.
A20-2. Отдельно после подтверждённого second прервать ожидающую fiber и дождаться завершения. Проверить first, один маркер. В обоих случаях reload и RPC работают, закрытие плагина и reload не повторяют финализатор. У редактора нет самостоятельного финализатора.
