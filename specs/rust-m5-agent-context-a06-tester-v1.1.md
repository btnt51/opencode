# E6-A1 · A06 · tester v1.1

Только `M5.09.r.agent.list.error`. В этой итерации выполнить только текущую строку.

## A06

Перехватить отказ get для отсутствующего ID с сообщением «Agent not found: <id>». Сразу вызвать list, подтвердить наличие sc-agent и сверить с последующим корректным get. Отказ относится к get. У list нет отдельного объявленного отказа.

Проверять только ctx.agent плагина Promise V2, отдельно от редактора. В текущем каталоге get({agentID}) и list() дают {location,data}. Возвращается один Agent.Info или массив. Для чтения добавить через публичный transform синхронное editor.update("sc-agent", agent => { agent.description = "SC seeded agent" }). При запросе с текущим расположением проверить каталог и значение. У get и list отсутствует дополнительное требование порядка. Эти три метода не создают собственную область действия или финализатор. Наблюдаемый финализатор принадлежит плагину.

Публичный CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST. Запросы JSONL {id,op,...}, ответы {id,ok:true,result} или {id,ok:false,error:{code,message}}. instance.open с mode, абсолютным directory и plugins:[absolute-plugin] даёт {instance}. Для rpc.call задать instance,rpcID,method,input,timeoutMs. Завершить instance.dispose и close, дождаться EOF и успешного выхода. Сохранять изоляцию M4. Проверяется вызов метода в плагине, один только agents.list не подходит.

Сначала короткий план. Писать только в /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/. Публичные импорты Plugin, Rpc из @opencode/plugin для Promise, из @opencode/plugin/effect для Effect с Effect и Schema из effect. Допустим общий драйвер и готовые тестовые плагины в этом каталоге. Читать можно публичные примеры в продуктовом rust/e2e/test_m1c_bridge.py, test_bridge_m1a.py, fixtures/m1c/, fixtures/m1a-*.ts и публичные контракты CLI. Не читать или исследовать реализацию, внутренние фикстуры Core, зависимости или карты доказательств.

Использовать реальные плагины без переписывания при запуске. Координатор предоставляет OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, доступные импорты плагина из каталога тестов и изолированные профили. Для своих временных копий доступны OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT. Запуск кандидата только координатором. В тесте ограничить время ожидания и обеспечить очистку. Не читать внутреннее состояние продукта, наблюдать только публичные результаты, собственные счётчики и маркеры. Можно использовать все уже принятые публичные тесты, драйвер и плагины в собственном каталоге. В рамках задания проверять только описанное под заголовком текущей строки. Не запускать unittest самостоятельно. Текущий модуль test_a06.py. Команда из rust/e2e — python3 -m unittest discover -s tests/agent-context -p 'test_a06.py' -v.
