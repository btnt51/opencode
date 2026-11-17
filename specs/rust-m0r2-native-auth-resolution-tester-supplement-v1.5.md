# Public tester operation supplement v1.5

DR01–06 и78-case oracle public appendixv1.1 неизменны. После резервирования attempt4:

Вы вправе и обязаны читать и редактировать собственные файлы
`rust/e2e/tests/native-auth-resolution/runner.ts` и `launcher.py`.
Они являются вашим тестовым стендом. Можно читать его standalone parser diagnostics.
Production inspection запрещён, но собственные файлы этим запретом не охвачены.

1. Верните краткий план исправлений.
2. Прочитайте оба своих файла и own diagnostics. Исправьте синтаксис и полные
   operational requirements public operationv1.1: immutable passing parse/hash reuse,
   private namespace и loopback-only isolation, enforced target/parent/scope deadlines,
   termination/root/process cleanup с начала setup, раздельный first failure/cleanup.
   Сохраните78 IDs, inputs и outcomes; не используйте any.
3. Сообщите coordinator, какие файлы и требования исправлены. Не запускайте readiness
   до завершения правок и команды coordinator. Не повторяйте неизменённый failed input.
4. По команде coordinator выполните один `--check --attempt4`. Первый failed gate —
   STOP без retry, сохранение evidence и отчёт.
5. Actual target запускает coordinator после PASS и подтверждения isolation.
   Passing parse reuse только при совпадении hashes обоих inputs.

Writes только свой test directory. Не читать production/private briefs/other fixtures.
Недостаточный контракт сообщайте до запуска.
