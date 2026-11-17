# Public supplement v1d — unchanged Console OC01–06

Use public Effect namespace type (named type import is allowed before setup):
```ts
import type { Effect } from "effect"
let cancel: (() => Effect.Effect<void>) | undefined
```
Dynamic runtime Effect values remain after owned setup; a local named binding may
shadow the type import in its narrower scope. Public oauth.cancel has no required
service context. Capture Effect.exit(cancel()) in guaranteed finalization. Cancellation
and error-recording marker finalizers return void with no service context. Do not use
generic ReturnType<typeof Effect.gen>, which loses these guarantees. Fully provided,
scoped graph must fit Effect.Effect<void, unknown> with required environment never;
keep Location/application Layer nesting and outer Effect.exit. No casts/any to silence.

Narrow and retain once:
```ts
const port = receiver.port
if (typeof port !== "number" || !Number.isInteger(port) || port < 1 || port > 65535)
  throw new Error("Invalid owned receiver port")
```
Use captured number for origin, serialized port and TCP after shutdown. No oracle or
operational requirement changes. Fresh strict precedes readiness/runtime; first failed
gate stops attempt. No production/helper edits.
