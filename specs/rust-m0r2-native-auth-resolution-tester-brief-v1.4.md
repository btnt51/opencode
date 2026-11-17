# Public tester brief v1.4 — M0.32.r02.direct-auth-resolution

Сначала вернуть test plan. Разрешённые записи только
`rust/e2e/tests/native-auth-resolution/`, включая launcher. Вы не одни в workspace;
сохраняйте чужую работу.

Обязательное приложение: [публичная операция и 78-case oracle](rust-m0r2-native-auth-resolution-public-operation-v1.1.md).

- DR01: сообщить фактически выполненные case IDs и public outcomes; квалифицировать
  только первое разрешение auth.
- DR02: 49 LLM случаев через genuine публичный route.auth.apply(AuthInput), точные
  headers, seed preservation, Azure authorization removal и prescribed typed errors.
- DR03: 29 opaque случаев через public routes и genuine RequestExecutor.fetchLayer.
  Owned receiver возвращает 401 JSON `{"error":{"message":"DR_STOP"}}`.
  CA01: Bearer OPT, один capture, Authentication/401. CA03: ноль captures,
  InvalidRequest с установленным prefix. DG04: authorization отсутствует.
- DR04: свежие configure/selector/ConfigProvider; construction и first-load
  bindings согласно приложению. Default cloud discovery запрещён.
- DR05: чистое синтетическое окружение до imports, owned roots, private namespaces,
  только loopback. Target ≤180s, parent ≤210s, scope close ≤10s. Фиксировать actual
  release/receiver refusal, reap/root cleanup, включая setup failure/termination.
- DR06: сохранять исход до assertions; первый failed gate STOP без retry.
  Expected typed failures — успешные наблюдения. Python AST и own-input TS parse
  обязательны до target. Immutable passing parse переиспользуется лишь при совпадении
  input hashes. Failure и cleanup сообщать отдельно.

Из `rust/e2e`: `python3 tests/native-auth-resolution/launcher.py --check --attempt3`.
Actual `--run --attempt3` запускает coordinator в проверенной изоляции после readiness.
Не запускать target самостоятельно вне неё.

Bun `/home/btnt51/.bun/bin/bun` 1.4.2; Effect 4.0.0-rc.112. Import-only targets
baseline packages/ai и его node_modules/effect заданы приложением; без install.
Не читать production, другие fixtures/helpers, private briefs/diffs или causes/stacks.
Недостаточный контракт возвращать analyst. Отчёт: completed count, failed stage/case,
public observations, cleanup, evidence paths/hashes.
