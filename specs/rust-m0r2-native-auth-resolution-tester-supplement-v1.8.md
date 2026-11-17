# Public tester supplement v1.8

DR01–06 и78oracle неизменны. Публичные imports:
```ts
import type { AIError } from "@opencode/ai/schema/errors"
import { serve } from "bun"
```
schema/errors заменяет ошибочный bare schema. Используйте named serve и
ReturnType<typeof serve> вместо неразрешённого глобального Bun.

Для types bun разрешена import-only ссылка own node_modules/@types/bun на
`/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/@types/bun`.
Никаких install/dependency store writes.

- SpeechModel.route kind stream: generate(request,execute), без queued/start.
- ImageModel/TranscriptionModel route: queued.start, остальные.generate.
- EvaluationModel.route.evaluate(request,execute).
- Execute callback: RequestExecutor.Interface['execute']; operation:
  Effect.Effect<unknown,AIError>.

Own bindings maps явно Record<string,string>; отсутствующие ключи не undefined.
Обязательные DR_ORIGIN/DR_CASES проверять boundary, возвращающим string.
После serve({hostname:127.0.0.1,port:0,...}) подтвердить number server.port перед
receiver/TCP использованием; отсутствие порта setup failure. Named serve даёт
contextual fetch request typing; при необходимости public Request.
AIError допускает отсутствие reason.http, status читать optional; Authentication
oracle требует401, отсутствие status проваливает сравнение.

Сначала corrections, затем отчёт coordinator без checks. Coordinator запускает
standalone typecheck, parse readiness иisolatedtarget. Первый failed gate STOP.
Никаких production reads/any/unsafe casts/oracle changes.
