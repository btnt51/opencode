# Public tester brief v1 — M0.32.r02.GAP-IAM / 1-003

Сначала test plan, затем записи только rust/e2e/tests/iam-resolution/.
Вы не одни в workspace; сохраняйте чужие изменения. Обязателен
[public operation appendix](rust-m0r2-iam-public-operation-v1.md).

- IAM01: fixed oracle неизменен; прежние bearer cases не повторять.
- IAM02: настоящие public facades/Auth, без SDK/Auth/HTTP substitution.
- IAM03: outcome/captures до assertion; selected key/session/scope и typed errors.
  Synthetic headers сохранять plain objects без toJSON/redaction.
- IAM04: fresh Bun child, новая factory/selector и одно first apply. Process env
  до construction; ConfigProvider не заменяет env зависимости.
- IAM05: private namespaces/loopback proof до imports, raw JSON до validation;
  real TCP ECONNREFUSED на прежнем числовом port после stop и до exit. Actual
  scope-close markers, enforced10s; native≤180s,parent с cleanup≤210s. Bounded
  signal/reap/root cleanup; root не пропускается при prior cleanup error.
- IAM06: закончить corrections и ждать coordinator. Strict typecheck, AST/parse,
  regression до target; первый failed gate STOP, immutable evidence, no retry.

Public imports: AmazonBedrock/AmazonBedrockMantle из @opencode/ai/providers;
Auth из @opencode/ai/route/auth; Effect/ConfigProvider из effect; Headers из
effect/unstable/http; serve/file/write из bun. Auth.Definition.apply(Auth.AuthInput)
возвращает Effect.Effect<Headers.Headers,Auth.AuthError>; эти типы либо inference,
без any/unsafe casts.

Bun /home/btnt51/.bun/bin/bun1.4.2. Own package symlinks:
- @opencode/ai → /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai;
- effect → его node_modules/effect;
- @types/bun → его node_modules/@types/bun.
Проверить is_symlink/lstat/resolve, не создавать nested links внутри directory.
Менять только свои entries, без installs/store writes.

Strict own tsconfig: include runner.ts; strict/noEmit/skipLibCheck true;
target ESNext,module Preserve,moduleResolution Bundler,types bun,
lib ESNext/DOM/DOM.Iterable. Own package typecheck script:
`bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json`.

Coordinator из own directory запускает `PATH=/home/btnt51/.bun/bin:$PATH bun run typecheck`
и `python3 -m unittest test_cleanup.py`; из rust/e2e —
`python3 tests/iam-resolution/launcher.py --check --attempt1`, затем isolated --run.
Перед gates — corrections-complete report; не запускать самостоятельно.

Читать только PUBLIC documents и собственные files/diagnostics. Не читать
production, private briefs, другие fixtures/helpers, causes/stacks. Отчёт:
actual IDs/projections/counts, first failure, cleanup и hashes.
