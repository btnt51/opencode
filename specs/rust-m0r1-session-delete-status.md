# M0.11 — session delete reference

**Принят конечный reference, final review CLEAR.** SESSDELETE01–04,
briefs v1.0.2. Independent runtime **1/1 PASS,53.986с**, два CLI delete calls.

| Вызов | Подтверждённый результат |
| --- | --- |
| Existing target | exit0, stdout Session ses_sessdelete_target deleted+LF, stderr empty |
| Repeat same ID | exit1, stdout empty, stderr Session not found: ses_sessdelete_target+LF |

Четыре собственные сессии: empty template, target с двумя user messages/file,
empty child target и unrelated sentinel с типизированной историей. Typed messages
и полное вложение независимо сверены с объявленным fixture. До удаления parentID
ребёнка проверен через экспорт, публичный список детей содержит ровно child.
После каждого CLI-вызова target и child возвращают404 из detail И export API.
Template/sentinel canonical exports полностью совпадают с первоначальными после
каждого вызова. Top-level inventory меняется3→2 без повторного создания сессий;
activeempty, serviceidentity stable, configbytes сохранены.

Frozen TestMcpList API/runtime переиспользованы; production/sharedhelpers не
менялись. Initial capture — отдельный gate, не unittest acceptance. Один static
correction round уточнил setup/result keys/fixture/HTTP retention до запуска;
runtime прошёл с первого запуска. Внешний OS witness подтвердил один live
generation по PID/start identity/owned CWD, затем originalnonrunning/rootabsent;
точный stopped status подтверждён helper cleanup. OS daemon exit code не заявлен.

Bun check **35/35,3.362с,cached**; AST/globalnames/diff и SHA256 audit PASS.
Полные originalJSON и CLIresults приватны/hash-bound независимо имён файлов;
координатор публикует отдельные рекурсивно очищенные JSON-проекции всей структуры,
включая inherited service/preflight/cleanup/fallbackstderr, с хешами исходников.
Допущенные логические строки CLI сохранены отдельно. Encoded authentication header
отсутствует; synthetic history/file markers намеренно публичны. Модели/реальные
учётные записи/пользовательские данные не использовались. Baseline tracked clean.

[Qualification](rust-m0r1-session-delete-qualification.json),
[manifest](evidence/rust-m0r1-session-delete/manifest.json),
[public archive](evidence/rust-m0r1-session-delete/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-session-delete/matrix-reconciliation.json).

Все969ID и original operations/input_variants сохранены; матрица797accepted/172
missing, wholecommands0. Три standalone/server/sessionID residuals остаются
missing/partial M0.29; help/parser evidence переиспользован без rerun. Другие
деревья/состояния/режимы/платформы и полная Rust parity остаются открытыми.

Следующий пункт **M0.12 — reference run**.
