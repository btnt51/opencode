# Public tester supplement v1.6

DR01–06, public operationv1.1,78outcomes и test write paths неизменны.
LH01: historical failed/preserved snapshots исключаются из lint, active tests
продолжают проверяться. Не менять snapshots/tests/expected outcomes ради lint.

Runtime4 assertions переиспользуются при неизменных inputs; native не повторять.
Coordinator выполняет root bun run check с Bun в PATH; это не новое native execution.

В отчёте отличать completed exact assertions от serialized evidence: redacted
headers не восстанавливать как непосредственно видимые значения. Указать limitation,
case count/verdict/evidence identity. Недостаток evidence сообщать coordinator.
Exact comparisons нельзя заменять wildcard matching.
