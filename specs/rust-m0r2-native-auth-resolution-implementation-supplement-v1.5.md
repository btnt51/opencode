# Private operation supplement v1.5

Analyst: DR01–06 и78-case oracle неизменны. Production writes NONE.
Попытка3 unsuccessful: неизменённый fixture снова не прошёл parse, native0.
Сохранить failed1–3, резервировать4 в том же budget_id.

До проверок tester читает и исправляет свои runner/launcher: VE04 syntax,
hash-bound immutable passing parse reuse, namespace readiness/loopback restriction,
root cleanup с создания, enforced deadlines/signal cleanup/reap, отдельный first
failure и cleanup, собственные any annotations. Диагностический rerun неизменённого
входа не заменяет исправление.

Coordinator получает конкретный diff/отчёт до единственного readiness gate.
Первый failed gate завершает попытку4, повторное исправление требует нового номера.
Target только после readiness в проверенной изоляции.

Операционное уточнение analystv1.5a: внешний coordinator создаёт namespaces,
launcher проверяет четыре отличающихся namespace IDs и actual loopback-only network
по [публичному уточнению](rust-m0r2-native-auth-resolution-public-isolation-v1.5a.md).
DR01–06 и78oracles не изменены.
