# 5-016 / M4.08.r01 — публичный контракт v1

Сначала отправить план. Тестовый путь `rust/e2e/tests/filesystem-policy/test_workspace_write.py`. Разрешены публичный JSONL Agent API и тестовый transport. Координатор предоставляет исполняемые файлы, owned workspace и artifacts.

**FSWRITE01.** Поднять logical agent с `--tool-policy write --filesystem-policy ABS_JSON`, документ `{"enabled":true}`, formatter выключен. `notes/` изначально отсутствует. Local provider вызывает `write({path:"notes/allowed.txt",content:"M057_ALLOWED\n"})`. Ожидается создание родителя и файла с точными байтами. Native output — `{operation:"write",target:ABS_TARGET,resource:"notes/allowed.txt",existed:false}`; exact model text `Created file successfully: notes/allowed.txt`, isError false.

**FSWRITE02.** Неверный документ и несовместимая комбинация дают `INVALID_ARGUMENTS` до READY. Обычная trusted запись без опции сохраняет прежний контракт. Scoped traversal/symlink сравнения идут в следующих историях.

**FSWRITE03.** Completion и публичная история сохраняют call ID и результат, модель получает exact content во втором запросе и фиксирует `WRITE_DONE`. Свежий prompt в той же Session даёт `NEXT_DONE`. Сверить bytes файла независимым чтением и неизменность прочих fixture entries. Сохранить публичные observations до assertions, завершить owned agent/provider/resources во всех Timeouts/errors. Close, exit, reap, pipes/readers подтверждены.

Координатор запускает runtime; tester выполняет AST/checks. Параметры окружения — `ROOT_FILESYSTEM_RUST_BIN`, `ROOT_FILESYSTEM_BUN`, `ROOT_FILESYSTEM_HOST`, `ROOT_FILESYSTEM_PROJECT_DIR`, `ROOT_FILESYSTEM_ARTIFACT_DIR`.
