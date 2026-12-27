# A18 · M5.09.r.editor.agent.default.error · implementation v1.1

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-011 /tasks/18

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

Основание К — закреплённый plugin.ts 65–77,201–237,304–309. Причина уходит в серверный журнал.
A18-1. В Promise назначить отсутствующий ID, hidden и subagent. Каждый раз успешный list с видимым primary build первым. Без пригодного build первым становится первый видимый primary/all. В полностью непригодном наборе list успешен и сохраняет записи. Проверить очистку явного выбора default(undefined).
A18-2. При повторном callback перед исключением изменить default. Проверить откат выбора к здоровому fallback. Два Promise-плагина. Проверить начальные записи и RPC обоих. Включить в одном исключение "A18 private callback failure" после частичного изменения агента в callback. Здоровый вызывает reload, получает void. Дождаться в ctx.plugin.list().data у виновника state.status failed, state.error точно "Plugin disabled after agent.transform failed. Check server logs for details." и state.ref по ^err_[0-9a-f]{8}$. Исходного текста нет в error. RPC виновника недоступен, прежний и частичный вклады исчезли по get/list. Здоровые записи и RPC сохранены. Повторный reload успешен, failed сохраняется.
A18-2. Маркер сбойного владельца один раз, не повторяется после reload и закрытия. Здоровый закрывается один раз только в конце.
