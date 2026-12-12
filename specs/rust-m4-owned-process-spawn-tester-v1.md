# 5-030 / M4.06.r01 — публичный контракт v1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-process/test_spawn.py`. Переиспользовать documented public Agent JSONL. Координатор предоставляет fresh project/artifacts, bounded benign fixture и локальный namespace.

**SPAWN01.** С logical shell profile вызвать `shell.create {command,cwd?,timeout?}`. Benign shell ожидает owned release marker. Ответ до release имеет `sh_…` ID, положительный отдельный PID, исходный command, normalized absolute cwd, `metadata:{}` и `time.started`. Этот PID относится к живому owned child. Unsupported policy возвращает `INVALID_REQUEST` до запуска и не создаёт marker. Ошибка создания не даёт действительный handle.

**SPAWN02.** Несколько `shell.get {shellID:ID}` возвращают тот же ID и command. Создать release, наблюдать естественное завершение собственного child и повторить get, сохраняя исходный handle/command. Использовать только собственные PID для read-only process witness. Unknown handle возвращает `NOT_FOUND`. Не добавлять assertions о подробном status transition, output cursor или stop API.

**SPAWN03.** Fixture остаётся неизменной вне declared markers. Captures предшествуют assertions. Проверить Agent close/reap и readers/pipes. В отдельной короткой проверке закрытие Agent при ещё живой owned команде завершает эту команду и не даёт ей создать late marker. При сбое cleanup может создать declared release, чтобы освободить собственную fixture. Зарегистрировать независимые cleanup callbacks, сохранить primary failure.

Координатор запускает Native/Original и проверяет локальные ресурсы. Tester выполняет static/AST. Прежний foreground shell корпус сохраняется.
