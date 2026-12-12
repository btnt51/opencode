# Публичная приёмка 5-011, версия 1

Переиспользовать существующий `NativeShellTests.test_native_shell_public_scenarios` и проверенные артефакты кандидата. Разрешённый тестовый путь `rust/e2e/tests/native-shell/test_shell.py`. Координатор сверяет сборку и сохраняет фактические наблюдения.

**CANCEL01**. Команда печатает `READY`, запускает потомка, который через две секунды записал бы marker в принадлежащем тесту каталоге, и ждёт его. Timeout 200 мс даёт stdout `READY\n`, пустой stderr, exit null, signal 15, timedOut true, cancelled false и truncated false. Через три секунды marker отсутствует.

**CANCEL02**. Та же команда с timeout 10000 мс отменяется после `READY` через публичный interrupt с ожиданием settlement. Interrupted true, resume error `INTERRUPTED`, result cancelled true и timedOut false. До отмены один запрос provider. Через три секунды marker отсутствует. После каждого случая новый prompt в исходном процессе и Session даёт `NEXT_DONE`.

**CANCEL03**. Проверить корреляцию, сохранённый tool history, фактическое исполнение marker assertions и lifecycle. Public close/reap успешны, принадлежащие тесту ресурсы закрыты. Сохранить первичную ошибку, если запись наблюдения тоже завершилась ошибкой.

Original coordinator повторяет только недоказанные timeout и активный DELETE через Shell API. Сохраняет `READY` и running до отмены, response status, вывод, состояние marker и очистку. Новые тесты нужны только при пробеле в имеющихся проверках.
