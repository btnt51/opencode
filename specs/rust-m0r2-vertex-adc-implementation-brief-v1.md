# Implementation brief v1 — M0.32.r02.GAP-ADC / 1-002

Цель: закрыть ADC.RESOLUTION — первое получение native Vertex ADC credentials
либо установленный отказ. Это следующий атомарный результат полного эпика 1.

- ADC01: сохранить принятые ADC.RULES, Google/Vertex Config contracts и DIRECT9.
  Explicit tokens, Express и child Auth.none повторно не требуются. Core CG/AV
  не наблюдали native acquisition; этот конкретный пробел обосновывает новый прогон.
- ADC02: ровно 16 случаев [публичного приложения](rust-m0r2-vertex-adc-public-operation-v1.md).
  Настоящие native facades и google-auth-library10.5.0; никакой подмены SDK,
  transport или Auth services. Собственные ADC/subject files и HTTP receiver —
  входы публичной зависимости.
- ADC03: точные plain-object header/error projections и capture counts приложения.
  Синтетические значения сохранять без serializer redaction.
- ADC04: новый Bun child на случай, новая factory/selector и первое auth.apply.
  Это исключает module-level ADC/metadata caches без introspection/reset.
- ADC05: private user/mount/PID/network namespaces, только loopback. Clean env
  без HOME/APPDATA/proxy/user credentials, не переназначать HOME/APPDATA.
  Target total≤180s, parent≤210s, scope close≤10s. Receiver stop/TCP refusal до
  child exit; owned children reaped и roots removed. First failure/cleanup отдельно.
- ADC06: сначала plan/corrections, затем strict typecheck, Python AST/own TS parse,
  один isolated target. Первый failed gate STOP. Приёмка: 16 exact PASS, cleanup,
  reuse/applicability, root canonical check и reviewer CLEAR.

Pinned baseline:3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Shared native Vertex auth
делегирует default acquisition GoogleAuth; ошибки/empty token превращаются в
MissingCredentialError. File ADC приоритетен; явный project исключает discovery.
Metadata используется только через заданный owned host.

Ownership: production writes NONE. Tester owns `rust/e2e/tests/vertex-adc-resolution/`,
package/tsconfig/import-only links/evidence. Coordinator owns briefs, соответствующие
specs/evidence, qualification/status и budget. Попытка1/14 зарезервирована.

Не входят реальные credentials/cloud/model requests, повторный refresh/lifecycle,
signing parity и полная upstream credential-type/platform matrix. Первый SDK
exchange не доказывает последующий refresh. Завершение leaf не завершает эпик.
