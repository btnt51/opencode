# 5-029 / M4.13.r03 — реализация v1

Кандидат `a837db888e`. Read-only diff завершённого prompt в logical Agent. Публичный JSONL вход `session.diff {sessionID,from?}` использует item ID prompt в данной Session. Без from выбирается последний user item. Ответ `{data:[...]}`. Original wire surface — `GET /api/session/SESSION/diff?from=USER_ID&context=3`. HTTP/TUI capability не расширяется.

**DIFF01.** В owned Git repo обычный model write меняет tracked.txt с `one\n` на `two\n`. Из выбранных записанных start/end деревьев вернуть один объект с `file:"tracked.txt"`, `status:"modified"`, `additions:1`, `deletions:1` и exact Git patch с конечным LF. Координатор сверяет Git oracle и Original HTTP. Остальные поля FileDiff не добавляются.

**DIFF02.** Результат того же prompt после natural close/reopen той же Session/DB/project совпадает. Unknown Session или неизвестный/чужой from дают `NOT_FOUND`. Известная Session без снимков даёт `{data:[]}`. Неверные аргументы, активные prompt, диапазоны, переключение Location и неподдержанные параметры дают `INVALID_REQUEST`. Валидировать до выбора снимков от другой Session/project.

**DIFF03.** Операция использует первый записанный start и последний end данного завершённого prompt в пределах одного Location. Она не захватывает live working copy и не меняет source HEAD/index/worktree, историю или сохранённые snapshot IDs/objects. Явно передать только обязательные поля FileDiff. Использовать production default full-file context, совпадающий с Original; в данном одноcтрочном fixture context 3 даёт те же байты.

Implementation owner меняет только Native Agent command dispatch/history selection и scoped bridge snapshot diff. Переиспользовать storage binding из 5-027 и `Snapshot.diff` в обычном project scope. Не вызывать TS SessionRunner. Не держать DB lock во время bridge RPC. Существующие history/event записи без snapshot metadata читаются. Не добавлять API для произвольных Git tree IDs.

Tester owns focused test under `rust/e2e/tests/native-snapshot/`. Сохраняются существующие capture/exclusion/cleanup. Координатор проверяет actual Original HTTP до/после reopen, paired Native, offline Rust build/fmt/test/clippy, bridge typecheck, canonical check и ревью. Revert и broad filters остаются отдельными историями.
