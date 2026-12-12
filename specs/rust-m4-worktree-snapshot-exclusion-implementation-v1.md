# 5-028 / M4.13.r02 — реализация v1

Кандидат `4c87ef95f8`. Один отдельный untracked synthetic файл, исключённый исходным Git. При совпадении поведения правки production не нужны.

**EXCLUDE01.** В новой owned Git fixture исходный tracked `tracked.txt` содержит `one\n`. Файл `excluded.key` имеет mode 0600 и synthetic bytes. Запись `excluded.key\n` находится в `.git/info/exclude`. Agent с включёнными снимками меняет tracked.txt на `two\n`, затем выполняет text-only continuation. Оба public tree ID совпадают с independently computed деревьями без `excluded.key`. Read-only traversal actual store подтверждает только ожидаемый tracked path и точные bytes в обоих деревьях.

**EXCLUDE02.** Независимо вычислить synthetic Git blob hash с `git hash-object` без записи. Координатор проверяет отсутствие объекта в свежем исходном Git и в действительном snapshot store через `git cat-file -e`, включая недостижимый blob. Проверки действуют только на owned fixture и этот synthetic ключ.

**EXCLUDE03.** Excluded file bytes/mode и ignore rule сохраняются. HEAD, source index и остальные элементы fixture сохраняются, кроме ожидаемой правки tracked.txt. Тот же результат и history/reopen/continuation, что в 5-027. Captures предшествуют assertions. Проверить завершение всех owned ресурсов. Родное значение synthetic fixture в итоговых документах представлять как length/hash/outcome.

Pinned Original `Snapshot.capture` передаёт исходный repo в `Git.tree.capture`, который исключает ignored untracked candidates. Для фактического эффекта выполнить ровно один owned Original профиль 5-027 с дополнительным ignored файлом. Fresh store и raw object check обязательны. Связать результаты с реальным Rust. Tester owns public test under `rust/e2e/tests/native-snapshot/`, без чтения внутренностей store, которые проверяет координатор отдельно. Обязательны сохранённый 5-027, canonical check и ревью. Tracked ignored files, redaction, diff, restore за пределами этой истории.
