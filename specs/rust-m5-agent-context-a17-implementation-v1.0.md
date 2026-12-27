# A17 · M5.09.r.editor.agent.default.transform-order · implementation v1.0

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-011 /tasks/19

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

A17-1. Promise transform создаёт видимых primary build, a17-first, a17-second. Выбрать first через editor.default, потом second отдельной регистрацией. Проверять первого в list после каждого шага. При reload журнал вызовов first,second, выбран second. Снятие поздней регистрации возвращает first.
A17-2. Отдельное default(undefined) возвращает выбор build. Проверить строго undefined у результата вызовов default.
