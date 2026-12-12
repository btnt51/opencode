# 5-031 / M4.06.r02 — публичный контракт v1.1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-process/test_status.py`. Документированный public Agent alias. Координатор предоставляет fresh project, artifacts и binaries. Профиль — explicit logical shell без configured permission, filesystem и network policies.

**STATUS01.** `shell.create` запускает bounded benign command, ожидающую свой release marker. Result содержит status running. Повторные `shell.get {shellID:ID}` до release возвращают running и те же ID, command, cwd, pid, metadata и started. Поля exit, signal и time.completed отсутствуют.

**STATUS02.** Создать owned release. Poll get с общим deadline до exited. Ожидается exit 0, отсутствие signal, неизменный started, completed в Unix ms не меньше started. Повторный get сохраняет terminal fields и completed. Отдельная bounded owned command без signal handlers завершается по timeout с `status:"timeout"`, `signal:"SIGTERM"`, без exit, с прежним started и completed не меньше started. Сохраняются identity, повторный get и проверка reap для собственного PID.

**STATUS03.** Во всех captures running не смешивается с terminal fields. Unknown handle даёт NOT_FOUND, get с неверным типом ID даёт INVALID_REQUEST. Public close/reap и закрытие readers/pipes завершаются штатно.

Сохранять captures до assertions. При сбое разрешено создать только собственный release marker и независимо выполнить cleanup. Сохранить primary failure. Координатор выполняет runtime и сверяет принятые Original receipts. Tester выполняет static/AST. Объём ограничен двумя описанными terminal cases.
