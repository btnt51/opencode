# Public tester brief v1 — M0.32.r02.GAP-ADC / 1-002

Сначала верните test plan. Изменять только `rust/e2e/tests/vertex-adc-resolution/`.
Вы не одни в workspace; чужие изменения сохраняйте.
Обязательное [публичное приложение](rust-m0r2-vertex-adc-public-operation-v1.md)
содержит все 16 inputs/oracles.

- ADC01: API, IDs и outcomes неизменны. Принятые explicit-token/Express случаи
  повторять не требуется.
- ADC02: genuine public Vertex facades; собственные ADC inputs/loopback receiver,
  без SDK/transport mocks.
- ADC03: сохранять outcome до assertion; точные headers/errors/capture counts.
  Typed expected failures успешны. Выбранные header strings копировать в обычный
  объект, исключая serializer redaction синтетических значений.
- ADC04: отдельный fresh Bun child, новая factory/selector и первый Auth.apply.
  Cache не читать/не сбрасывать.
- ADC05: соблюдать [public isolation contract](rust-m0r2-native-auth-resolution-public-isolation-v1.5a.md).
  Coordinator создаёт namespaces/DR_HOST_NS; launcher проверяет IDs и actual сеть
  до native imports. Clean env без HOME/APPDATA/proxy/user credentials.
  Target total≤180s,parent≤210s,scope close≤10s. Receiver stop+TCP refusal до child
  exit; reap/root removal, включая setup/termination failure.
- ADC06: завершить corrections и сообщить coordinator до gates. Первый failed gate
  STOP/evidence/no retry. Actual isolated --run выполняет coordinator.

Public imports: GoogleVertex/GoogleVertexChat/GoogleVertexMessages/GoogleVertexResponses
из @opencode/ai/providers; Auth из @opencode/ai/route/auth; Effect/ConfigProvider из
effect; Headers из effect/unstable/http; serve из bun. Types Auth.Definition,
Auth.AuthInput,Auth.AuthError,Headers.Headers либо inference; без any/fabricated types.

Bun /home/btnt51/.bun/bin/bun1.4.2. Own import-only links: @opencode/ai →
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai; effect и @types/bun →
его node_modules/effect и node_modules/@types/bun. Никаких installs/store writes.

Own strict tsconfig: include runner.ts, strict/noEmit/skipLibCheck true,
target ESNext,module Preserve,moduleResolution Bundler,types bun,
lib ESNext/DOM/DOM.Iterable. Own package script typecheck:
`bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json`.

Coordinator запускает из own directory `PATH=/home/btnt51/.bun/bin:$PATH bun run typecheck`;
из rust/e2e — `python3 tests/vertex-adc-resolution/launcher.py --check --attempt1`,
затем изолированный --run --attempt1. Compiler diagnostics только own input.
Не читать production, другие fixtures/helpers, private briefs/diffs/causes/stacks.
Отчёт: actual IDs/outcomes/counts, first failure, cleanup и evidence hashes.
