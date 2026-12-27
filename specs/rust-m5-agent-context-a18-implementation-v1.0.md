# A18 · M5.09.r.editor.agent.default.error · implementation v1.0

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-011 /tasks/18

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

A18-1. В Promise при default отсутствующего ID, hidden и subagent проверить успешный list с видимым primary build первым. Без пригодного build первым становится первый видимый primary/all. В полностью непригодном наборе list успешен и сохраняет записи.
A18-2. Отдельный сбойный плагин меняет default и бросает уникальную ошибку. Здоровый наблюдает успешный reload, failed-status с текстом и agent.transform, откат выбора, отключение виновника, однократную очистку и сохранение здорового плагина.
