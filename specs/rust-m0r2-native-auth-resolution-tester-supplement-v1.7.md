# Public tester supplement v1.7

DR01–06 и78oracle неизменны. Сначала plan, затем own corrections, затем gates.

Public imports/types:
```ts
import { Auth } from "@opencode/ai/route/auth"
import { RequestExecutor } from "@opencode/ai/route/executor"
import type { AIError } from "@opencode/ai/schema"
```

Auth.Definition.apply(Auth.AuthInput) возвращает
Effect.Effect<Headers.Headers, Auth.AuthError>. LLM helpers используют этот exported
type либо inference конкретного public selector, сохраняя construction/apply bindings.
RequestExecutor.Interface['execute'] — public transport callback type.
Opaque operation callback может возвращать Effect.Effect<unknown, AIError>;
конкретные model/request/route сохраняют inference.

Public model/request exports:
- @opencode/ai/speech: SpeechModel, SpeechRequest;
- @opencode/ai/image: ImageModel, ImageRequest;
- @opencode/ai/transcription: TranscriptionModel, TranscriptionRequest;
- @opencode/ai/experimental/evaluation: EvaluationModel, EvaluationRequest.

Media route kind queued предоставляет start, inline/stream — generate.
Evaluation route предоставляет evaluate. Не требуйте все методы от каждого model.
Сохранить named service binding и genuine fetch layer.

В своём test directory создать tsconfig.json: include runner.ts, noEmit/strict/
skipLibCheck true, target ESNext, module Preserve, moduleResolution Bundler,
types bun, lib ESNext/DOM/DOM.Iterable. Использовать import-only dependency links.
В собственном package.json type module, script typecheck:
`bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json`.
Coordinator из этого directory запускает `bun run typecheck` с Bun PATH.
Compiler output coordinator санитизирует до own-input diagnostics, не передаёт production diagnostics.

Allowed writes дополнительно package.json/tsconfig.json/dependency links в своём
test directory. Никаких production reads, any/fabricated contracts/unsafe casts.
До readiness сначала завершить все corrections и сообщить coordinator.
Target только coordinator после readiness. Oracle не менять.
