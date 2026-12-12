# Публичная приёмка 5-005, версия 1

План перед записью. Тест в `rust/e2e/tests/native-shell/test_shell.py` с готовыми публичными Agent/provider/scenario операциями. Координатор предоставляет `ROOT_SHELL_RUST_BIN`, `ROOT_SHELL_BUN`, `ROOT_SHELL_HOST`, `ROOT_SHELL_ARTIFACT_DIR`. Legacy shell-enabled, logical accounting, managed recovery, fresh DB и loopback-only provider.

- **CWD01**. Создать физический `cwd-work` внутри owned project, отличающийся от его корня. Вызвать `shell` с `{command:"pwd",workdir:ABS_WORK,timeout:5000}`. stdout ровно `ABS_WORK+"\n"`, stderr пуст, exit 0, signal null, timedOut/cancelled/truncated false.
- **CWD02**. События stdout собираются в тот же результат. Публичная история и второй запрос провайдера сохраняют tool result и call ID. Ровно два запроса, финальный `CASE_DONE`.
- **CWD03**. Сохранить реальные публичные наблюдения до assertions, включая неуспешный исход. Исходные fixtures не меняются. Публичный close возвращает ok/result null, агент reaped с exit 0 за десять секунд, provider/pipes/readers закрыты. Ошибка capture/persist после успешной операции означает failure, более раннее исключение сохраняется.

AST-only у тестера. Координатор запускает узкий метод и сравнивает с `pwd` через Original Shell API, явно задавая `cwd`.
