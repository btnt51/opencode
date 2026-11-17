# Implementation supplement v1.6

DR01–06 и78-case oracle неизменны. LH01: canonical lint проверяет active code/tests,
исключая только immutable historical invalid snapshots.

Ownership implementer; единственный config write path `.oxlintrc.json`.
В существующий ignorePatterns добавить только:
- `specs/evidence/rust-m0r2-native-auth-resolution/failed-attempt*/**`
- `rust/e2e/tests/config-catalog-discovery/attempt4-preserved/**`

Не расширять исключения на весь evidence/tests, не менять архивы/хэши, active tests,
oracle и остальные lint rules. Нативный runtime4 повторять не нужно: inputs неизменны.
Проверку выполняет coordinator: PATH с Bun, корневой `bun run check`.

LH01: Given invalid historical snapshots и active tests, when canonical check,
then archive parse errors отсутствуют, active files linted и full check PASS.

Evidence DR06: serialized Headers.toJSON может редактировать credential strings.
Exact header acceptance опирается на reviewer-verified in-memory exact matcher
и78 завершённых assertions runtime4, не wildcard либо реконструкцию redacted values.
