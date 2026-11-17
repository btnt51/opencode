# Implementation brief v1 — M0.32.r02.GAP-IAM / 1-003

Цель: первое native Bedrock/Mantle получение static/default credentials либо отказ;
очередной bounded результат полного эпика 1, не завершение всей работы.

- IAM01: сохранить принятые Bedrock/Mantle Config/auth-selection contracts.
  DIRECT9 BR01–04/BM01–04 уже наблюдал bearer selection/absence. Static/default
  acquisition не наблюдались ни source-only declarations, ни CG/AV.
- IAM02: ровно 16 случаев public appendix через настоящие AmazonBedrock/Mantle,
  первый route.auth.apply, @aws-sdk/credential-providers3.1057.0 и aws4fetch1.0.20.
  SDK/Auth/HTTP services не подменять.
- IAM03: наблюдать selected access key/session, SigV4 credential scope и typed
  authentication failure. 13 credential requests; invalid ECS запускает штатные
  dependency retries/fallback одной acquisition operation, не task retry.
- IAM04: fresh Bun child на case, новая factory/selector, одно apply; synthetic
  process env до construction. Обе AWS config-file locations — собственные files;
  никаких пользовательских AWS/SSO/process/web-identity/IMDS inputs.
- IAM05: private user/mount/PID/network namespaces, только loopback. Raw proof до
  assertions, explicit -4/-6. Native≤180s,parent с cleanup≤210s,scope close≤10s.
  Receiver stop/TCP refusal до child exit, bounded reap/root removal даже при
  прежней cleanup failure.
- IAM06: test plan и corrections-complete до gates. Strict standalone typecheck,
  AST/Bun.Transpiler parse, real-tempdir cleanup regression, isolated target,
  canonical check и reviewer CLEAR. Первый failed gate STOP без retry.

Pinned baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Native static Config
отличается от low-level Effect credential-source API: проверять facade, не helper.
Default chain создаётся при first application; SDK caches исключаются fresh children.

Ownership: production NONE; tester только rust/e2e/tests/iam-resolution/ (own
runner/launcher/package/tsconfig/import links/regression/evidence); coordinator
briefs, соответствующие evidence/qualification/status и общий ledger. Reserve1/14.

Не входят реальные cloud/model calls, пользовательские credentials, SDK mocks,
refresh/rotation/lifecycle, весь upstream credential/platform matrix, complete
SigV4 parity и принятие всего r02/M0.32. Точный oracle — public operation v1.
