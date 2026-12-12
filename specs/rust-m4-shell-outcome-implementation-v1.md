# Реализация 5-009 / M4.05.r05, версия 1

Попытка 6 после пяти общих циклов M4.05.a/b. `OUTCOME01` проверяет уже присутствующие в `NativeShellTests.test_native_shell_public_scenarios` две команды с точными stdout/stderr и exit 7 либо signal 11. Self-SIGSEGV применяется к собственной Bash-команде с отключёнными core dumps. `OUTCOME02` проверяет свежие запрос и `NEXT_DONE` в той же Session и процессе после каждого случая. `OUTCOME03` подтверждает корреляцию и cleanup с сохранёнными публичными наблюдениями.

В Original 2.3.2 `packages/core/src/shell.ts:1061–1083` преобразует signal failure в `signal` и не выставляет `exit`. `packages/schema/src/shell.ts` объявляет optional numeric exit и optional string signal. Прежний принятый M4.05.a/b проверил оба native исхода, а Original `3c50f3a` в том запуске не вернул signal. Один текущий Original профиль подтверждает точные terminal fields и вывод для обеих буквальных команд. После каждого случая `SURVIVED` подтверждает жизнеспособность того же Shell API и server process. Запись обеих команд и каждого контрольного вызова удаляется после получения вывода.

Использовать существующий native тест, если его доказательств достаточно. Изменение production требуется только при наблюдаемом расхождении. Нужны native corpus, bounded Original commands, canonical check и независимое ревью. При изменении продукта нужны Rust fmt/build/test/clippy.
