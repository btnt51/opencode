# 5-029 / M4.13.r03 — публичный контракт v1

Сначала представить план. Изменяемая область — тест `rust/e2e/tests/native-snapshot/test_snapshot.py`. Переиспользовать public Agent JSONL, fixture tracked.txt `one\n` и обычный write `two\n`. Координатор предоставляет manifest exact patch и ожидаемые Git tree IDs. Старые режимы capture/exclusion сохраняются.

**DIFF01.** После окончания prompt запросить `session.diff` с Session ID и from, равным его item ID. Ответ `{data:[{"file":"tracked.txt","status":"modified","additions":1,"deletions":1,"patch":...}]}`. Patch совпадает с Git oracle и содержит конечный LF. В этом fixture запрос по умолчанию возвращает тот же результат.

**DIFF02.** После natural close/reopen той же DB/project вернуть exact diff. Session без записанных снимков возвращает `{data:[]}`. Unknown Session или неизвестный/чужой from дают `NOT_FOUND`. Неверные данные и неподдержанные поля, например `to` или `context`, дают `INVALID_REQUEST`. Активные prompt и cross-Location range остаются недоступны на этом входе.

**DIFF03.** Сохранить публичную историю и fixture snapshots до/после diff. Source HEAD, raw index, mode и bytes не меняются. Точные сохранённые IDs читаются после reopen. Сохраняется прежняя provider корреляция. Captures предшествуют assertions. Проверенные независимые cleanup callbacks сохраняют первичную ошибку.

Координатор запускает runtime, отдельно связывает actual stored objects и Original HTTP. Tester выполняет static/AST. Не добавлять новые diff semantics, restore и внешние сценарии.
