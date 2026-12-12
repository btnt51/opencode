# 5-034 / M4.06.r05 — реализация v1

Кандидат `88c0c1c713c1b7e8e5294895c6b396cdce9c988b`. Публичный JSONL Agent и явный logical shell profile из 5-030.

**STOPREPEAT01.** Первый `shell.stop {shellID}` для существующего owned handle выполняет accepted stop/removal и возвращает ok/null. Повторный stop того же handle и stop неиспользованного valid `sh_…` также возвращают ok/null. Get/output после removal или для отсутствующего handle сохраняют NOT_FOUND.

**STOPREPEAT02.** Параллельная owned gated command B остаётся running с прежними ID/PID generation после repeat/unknown stops. После её release естественно завершается с exit0 и `WITNESS_DONE\n`. Отсутствие registry entry не приводит к отправке сигнала или изменению другой записи.

**STOPREPEAT03.** Прежняя валидация malformed requests сохраняется. Missing/non-string/empty shellID и неизвестные поля дают INVALID_REQUEST. Public PID input отсутствует. Cleanup, foreground и существующая успешная остановка сохраняются.

Изменение только в `rust/cli/src/agent/shell.rs`. После прежней валидации отсутствие registry entry возвращает null. Существующий owned worker, join, статус и removal после cleanup сохраняются.

К-основание — pinned `packages/server/src/handlers/shell.ts` перехватывает Shell.NotFoundError на уровне public DELETE и возвращает 204. Accepted 5-033 подтверждает первый stop и последующий GET404. Координатор проверяет repeat и unknown DELETE в одном managed Original запуске с двумя owned gated commands.

Обязательны focused Native test, Original probe, spawn/status/output/active-stop и trusted shell regressions, Rust build/fmt/test/clippy, canonical check и ревью. Тестовый владелец работает отдельно в `rust/e2e/tests/native-process/test_stop_repeat.py`.
