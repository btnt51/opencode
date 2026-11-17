# Implementation brief v1.4 — M0.32.r02.direct-auth-resolution

Автор: analyst. Story `1-001`. Production writes: **NONE**.
Неизменяемое приложение: [78 публичных случаев](rust-m0r2-native-auth-resolution-public-operation-v1.1.md).

- DR01: первый native auth результат; фактическое Н отделяется от композиции К.
- DR02: 49 LLM случаев через публичный route.auth.apply, точные headers/errors.
- DR03: 29 opaque media/evaluation случаев через genuine transport к owned 401.
- DR04: свежие selectors/ConfigProvider, раздельные construction/first-load bindings.
- DR05: private user/mount/PID/network namespaces, loopback-only; target ≤180s,
  parent ≤210s, scope close ≤10s, listener refusal до child exit, reap/root cleanup.
- DR06: Python AST и own TS parse до imports; immutable evidence; первый failed
  gate завершает попытку. Приёмка: 78 PASS, 43-namespace reconciliation, reviewer CLEAR.

Ownership: tester — `rust/e2e/tests/native-auth-resolution/`; coordinator — briefs,
evidence/status и текущая запись бюджета. Failed1/2 неизменяемы. Expectations не менять.

Аналитик установил: текущие runner/launcher совпадают с failed-attempt2. В VE04
не закрыт return object; launcher запрещает повторное использование passing parse,
не обеспечивает namespace gate, полные deadlines/termination cleanup. Это дефекты
тестового стенда, не доказанный production defect.

Возобновить попытку3/14: outcome и results/attempt3 отсутствуют; координатор
дополнительно не обнаружил процессов bun/python/unshare и evidence attempt3.
Счётчик не сбрасывать. Команды из `rust/e2e`: launcher.py `--check --attempt3`,
затем `--run --attempt3` внутри проверенной изоляции. ADC/IAM, lifecycle,
LOCAL/EXTERNAL и приёмка всего r02/M0.32 не входят в scope.
