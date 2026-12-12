# 5-027 / M4.13.r01 — публичный контракт v1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-snapshot/test_snapshot.py`. Можно читать тестовые помощники публичного Agent JSONL. Координатор предоставляет исполняемые файлы, manifest ожидаемых Git tree IDs, project, DB и artifacts вне worktree.

**SNAP01.** Owned Git repo содержит tracked `tracked.txt` с `one\n`, clean index/worktree. Запустить logical Agent с `--tool-policy write --snapshots true`. Local provider сначала вызывает write с `two\n`. Соответствующее assistant message в `session.history` содержит `snapshot:{start:ID,end:ID}`. ID различаются и равны ожидаемым. HEAD, index и file mode сохраняются. Рабочее дерево содержит одну ожидаемую правку и точные bytes.

**SNAP02.** Следующий text-only model step той же Session имеет snapshot start=end, оба равны end первого шага. После natural Agent close и нового Agent с той же DB и project публичная история сохраняет прежние IDs.

**SNAP03.** Проверить корреляцию write call/result, model continuation и history. Snapshot metadata отсутствует в фактических provider messages. Записать operations, captures и Git state до assertions. Подтвердить natural close/reap обоих Agents, provider и pipes/readers. Primary failure сохраняется при сбое capture/cleanup.

Координатор запускает runtime и сверяет Original. Tester выполняет static/AST. Не добавлять diff, restore, excluded/untracked и secret fixtures.
