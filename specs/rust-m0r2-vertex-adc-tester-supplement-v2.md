# Public tester operation supplement v2

ADC01–06 иv1/v1a/v1b oracle неизменны:16cases/9requests. После reserve2 разрешено
читать/исправлять свои runner/launcher/package/tsconfig/diagnostics, не production/
otherfixtures/helpers. Только task-specific launcher, без общегоframework.

## Import/type readiness

В своём node_modules нужны именно package symlinks:
- @opencode/ai → /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai;
- effect → /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/effect;
- @types/bun → /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/@types/bun.

Никаких installs/store writes; исправлять только свои ошибочныеentries.
Public named Bun imports по необходимости: `import {file,write,serve} from "bun"`.
Receiver type ReturnType<typeof serve>, fetch Request contextual typing.
Не полагаться на global Bun; argv можно читать через process.argv.
Strict standalone config v1 сохраняется.

## Обязательные observable guarantees

- Synthetic process.env установлен до factory construction. ConfigProvider
  дополняет environment, не заменяет env dependency.
- Fresh Bun child на case, без process/module/SDK cache reuse.
- Scope-close start перед фактическим закрытием Effect.scoped; end после
  runPromise settlement. Enforced10s closure timer; whole auth duration не является
  scope-close timing.
- Receiver stop, затем настоящий TCP connect к прежнему loopback port получает
  ECONNREFUSED. Сохранить timestamps; fetch/HTTP rejection недостаточен.
- Native total≤180s,parent includingcleanup≤210s реально обеспечены. Python parent
  SIGTERM/SIGINT запускает bounded owned process group termination/reap иroot removal.
  First failure/cleanupfailure отдельно.
- Evidence вне удаляемых roots, до assertions/root removal. Сохранять first failed
  stage/case иactualcompletedcases.

## CLI/readiness

Общий --attemptN. --check --attempt2 вне namespaces выполняет только Python AST
иown-input TS parse, без native imports/children/network. Immutable passingmanifest
с exactinputhashes; --run reuse только matchingPASS. Failed/incomplete evidence
не перезаписывать/не повторять.

Actual --run --attempt2 доnativeimports проверяет четыре namespacepairs, proc
текущего PIDnamespace иloopback-only network по public isolationcontract.
Missingisolation — failedsetup безfallback.

Закончить corrections исообщить coordinator до gates. Первый failedgate STOP,
no retry; unchangedfailedinput не проверять повторно.
