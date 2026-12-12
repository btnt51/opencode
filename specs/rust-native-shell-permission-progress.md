# M4.07.c2 — shell permission gates

**Принято на попытке 12/14.** Закрыт `M4.07.c2` на коммите `1704605d07980368ef91a927e1cf630a733e0961`. Rust сохраняет `PERMISSION_CORRECTED` и передаёт точный комментарий пользователя при отказе shell. Подтверждены 20 проверок Rust, 18 сопоставимых проверок Original 2.3.2, регрессии и независимое ревью. Родительский M4.07 остаётся частичным до приёмки c3. [Акт](evidence/rust-m4-shell-permission/attempt-12.json).

## Сохранённый checkpoint

**Не принято.** После принятого M4.07.c1 текущая задача — разобрать Bash-команды
и проверить разрешения до OS subprocess. Родитель M4.07 остаётся частичным.

Подготовлены точные нативные зависимости tree-sitter0.25.10 и
tree-sitter-bash0.25.0, соответствующие закреплённому Original. Cargo info успешно
загрузил оба crate; cargo fetch завершился0, lock добавляет4 пакета, совместимых
с Rust1.85.1. Сборка ожидает завершения реализации.

Существующие отдельные stdin/stdout/stderr pipes, process group, обработка
signal/timeout/cancel и продолжение того же агента сохраняются. Это не sandbox.
Внешние пути и external_directory parity остаются M4.07.c3, sandbox — M4.08.
Следующий gate: analyst briefs и конечный corpus → реализация и независимые
публичные тесты → Native → те же команды/решения на Original → checks/review/commit.

Локальная подготовка:rust/target/qualification/native-shell-permission-v100-r1/
dependency-preflight.json. Конечный контракт: SHELLPERM01–06,20 вызовов (18Original+2guards);
реализация и независимые публичные тесты выполняются в непересекающихся файлах.


Rust production frozen:7 разрешённых файлов, полный native Bash AST walk и
137Original saved-prefix entries. Build/fmt/clippy/Cargo tests, bridge typecheck
и canonical Bun checks прошли на совпадающих hashes. Production review не нашло
подтверждённых дефектов. Новый independent20-call test требует исправлений
expected bytes, async settlement/counts и строгого cleanup до первого Native
прогона. Trusted shell six-case regression запущена отдельно. Analyst v101
сохраняет прежний unsupported-profile startup guard через echo-once+config,
поскольку shell+config теперь намеренно поддерживается; Root выполнит весь
file-permission suite. Это checkpoint, не приёмка c2.
