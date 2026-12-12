# 5-028 / M4.13.r02 — публичный контракт v1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-snapshot/test_snapshot.py`. Переиспользовать главный публичный e2e 5-027. Без optional `ROOT_SNAPSHOT_EXCLUDED_SHA256` выполняется тот же обычный случай. При заданном ожидаемом SHA256 координатор создаёт owned untracked `excluded.key`, mode 0600, и соответствующее правило `.git/info/exclude`.

**EXCLUDE01.** В режиме исключения те же публичные tool, step, history/reopen и tree IDs для tracked.txt `one\n` → `two\n` совпадают с независимым manifest деревьев, где присутствует только tracked.txt.

**EXCLUDE02.** Координатор независимо проверяет отсутствие target path и synthetic blob в своих фактических сохранённых объектах. Tester проверяет public IDs и owned Git fixture, доступа к внутреннему хранилищу реализации не требуется.

**EXCLUDE03.** Зафиксировать path, length/SHA256/mode excluded файла и checksum ignore rule до запуска, после записи и после reopen. Сохранить результат `git check-ignore`, исходный raw index checksum, HEAD и state. Файл и правило неизменны, status показывает только ожидаемую правку. Сохраняются прежние completion/provider/history корреляция и зарегистрированный проверяемый cleanup. Captures предшествуют assertions, первичная ошибка сохраняется.

Координатор запускает режимы 5-027/5-028 и Original. Tester выполняет static/AST. Scope ограничен одним игнорируемым untracked fixture.
