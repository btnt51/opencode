# A14 · M5.09.r.agent.transform.error · implementation v1.1

Продукт rust/target/seq-refactor-worktree, epic-six. При подтверждённом расхождении разрешены rust/bridge-host/{main,sdk}.ts и необходимый транспорт rust/cli/src/. Без расхождения ничего не менять. Никаких тестовых API. Тесты, запуск проверок, документы и счётчик у других владельцев. Только текущая строка.
К по packages/core/src/{state,agent}.ts, host и адаптеру Promise 0cb1d0f04eade50562487292f53f5146cb07734d. Н по принятым актам 6-011/012, runtime50 и runtime65 для регистрации и ручного снятия, State17 для replay и rollback. Ручное dispose не доказывает автоматическое закрытие. Для автоматического закрытия Effect см. SC.TRANSFORM, SC.PLUGIN и SC.EDITOR, сверить наблюдение отдельно.
6-011 /tasks/6

Синхронный callback ctx.agent.transform возвращает void. В Promise await registration.dispose(), в Effect yield* registration.dispose. editor.update(id, fn) создаёт или меняет агента. editor.default(id | undefined) вызывается внутри callback. Публичные get/list возвращают {location,data}.

Основание К — закреплённый plugin.ts 65–77,201–237,304–309. Причина уходит в серверный журнал.
A14-1. Два Promise-плагина. Проверить начальные записи и RPC обоих. Включить в одном исключение "A14 private callback failure" после частичного изменения агента в callback. Здоровый вызывает reload, получает void. Дождаться в ctx.plugin.list().data у виновника state.status failed, state.error точно "Plugin disabled after agent.transform failed. Check server logs for details." и state.ref по ^err_[0-9a-f]{8}$. Исходного текста нет в error. RPC виновника недоступен, прежний и частичный вклады исчезли по get/list. Здоровые записи и RPC сохранены. Повторный reload успешен, failed сохраняется.
A14-2. Маркер сбойного владельца один раз, не повторяется после reload и закрытия. Здоровый закрывается один раз только в конце.
