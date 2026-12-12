# Реализация 5-007 / M4.05.r03, версия 1

История использует попытку 6 после пяти общих циклов M4.05.a/b. `STDIN01` проверяет чтение до EOF без данных и точный синтетический payload, поданный через pipe самой Bash-команды. Публичный бриф фиксирует одну буквальную четырёхстрочную команду с `&&` и `pipefail`, точный stdout `EOF\nDATA=6c696e652d6f6e650a6c696e652d74776f0a\n`, пустой stderr, exit 0, signal null, timedOut/cancelled/truncated false. Интерактивный ввод и prompt transport вне области истории.

`STDIN02` проверяет события вывода, tool result, публичную историю и provider continuation с тем же call ID, два запроса и финальный `CASE_DONE`. `STDIN03` проверяет снимки fixture, запись наблюдений до смысловых assertions, сохранение исходной ошибки в случае ошибки capture/persist и независимый cleanup. Публичный close успешен, агент завершается с exit 0 за десять секунд, provider/pipes/readers закрываются.

В исходниках Original 2.3.2 `packages/core/src/shell.ts` задаёт `stdin: "ignore"`, а `packages/protocol/src/groups/shell.ts` документирует неинтерактивный запуск. Акт M4.05.a/b подтверждает default EOF на ранее проверенной версии. Один сопоставимый запуск Original Shell API на 2.3.2 подтверждает этот вход и отсутствующий в акте pipe payload, состояние fixture и удаление shell.

Тестер владеет узкой проверкой в `rust/e2e/tests/native-shell/test_shell.py`. Переиспользовать Agent/provider и общий lifecycle 5-006, сохранив прежние assertions. Production-файл `rust/cli/src/agent/shell.rs` требует вмешательства только при наблюдаемом расхождении. Проверки включают matched Original, текущий Native, регрессию 5-006 при обобщении lifecycle, canonical check и независимое ревью. При изменении продукта нужны Rust fmt/build/test/clippy.
