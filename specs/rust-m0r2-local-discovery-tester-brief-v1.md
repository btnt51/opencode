# Public tester brief v1 — LOCAL01–06 / story1-004

First send test plan, then write only rust/e2e/tests/local-discovery/. You are not
alone; preserve others' edits. Read public-operation-v1 and tester-supplement-v1a.

- LOCAL01: use only published operations. No service/plugin replacement or manual
  provider/model editing. Never inspect production/private briefs/other fixtures.
- LOCAL02: genuine ServerProcess with owned LMStudio/Ollama/vLLM receivers. No
  inference/prompt/model generation or elected/live service connections.
- LOCAL03: four scenarios,17 first-cycle requests and three owned model IDs per
  appendix. Retain all responses and captures before assertions.
- LOCAL04: fresh process/server/root/origin; initial /api/model is not settled.
  Follow bounded positive polling and negative observation window. Subsequent
  periodic probes stay separate; negative result is not permanent unsupportedness.
- LOCAL05: private namespaces,loopback only,raw proof first; scope10/child120/
  native480/parent510 seconds including bounded cleanup. Real TCP ECONNREFUSED
  for saved app/fixture ports before child exit; unconditional root finalization
  and separate first operation/cleanup errors. Operational supplement is required.
- LOCAL06: corrections-complete before coordinator gates; first failure STOP.
  Strict typecheck, own parse/readiness, real cleanup/setup/route regressions,
  isolated run, canonical check, review. Do not run any gate yourself.

Public imports: ServerProcess from @opencode/server/process; type ServerOptions
from @opencode/server/options; Effect,Schema from effect; serve,file,write from bun.
ServerProcess.start<never,never>(options) is scoped. Narrow server.address._tag to
TcpAddress before .port. server.shutdown waits shutdown; disposal uses enclosing
Effect.scoped. Use named Bun imports and process.argv.

Own links @opencode/server -> /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server;
effect and @types/bun -> that package's node_modules/effect and node_modules/@types/bun.
Verify actual symlink metadata/resolve; no installs or target-store writes.
Strict own tsconfig includes runner.ts only; strict/noEmit/skipLibCheck true,
ESNext/Preserve/Bundler,types bun,libs ESNext/DOM/DOM.Iterable. Own typecheck script:
bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json.
Bun /home/btnt51/.bun/bin/bun. Coordinator runs own bun run typecheck and
python3 -m unittest test_cleanup.py, then from rust/e2e launcher --check --attempt1
and isolated --run --attempt1. First finish edits/report and wait for coordinator.
