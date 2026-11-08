# Public M3D retry-plugin fixture guide

Existing public V2 authoring APIs; no behavioral change. Companion briefs are
v1.5, public schedule v1.3; authoring APIs are unchanged. Fixtures belong under rust/e2e/fixtures/m3d and use
per-test synthetic temporary directories. Substitute absolute paths directly;
do not assume environment variables survive host startup.

## Registration

Promise import: Plugin from @opencode/plugin; Plugin.define({id,async setup(ctx)}).
Register with await ctx.session.hook("retry", async event => {...}, filter).
Optional filter is {providerID:string}; omit for all providers. Matching uses
 event.model.providerID. Sequential registration order preserves prior mutations.
Mutate event.decision; returning a replacement object does not replace it.

Effect import: Plugin from @opencode/plugin/effect and Effect from effect.
Plugin.define({id,effect:ctx=>Effect.gen(...)}); registration uses
 yield* ctx.session.hook("retry", callback, filter). Registration dispose is an
Effect: yield* registration.dispose. Scoped teardown also removes registration.

Public callback input:

```ts
{
  sessionID, agent,
  model: { id, providerID, variant? },
  error: { type, message, status? },
  attempt,
  decision: { retry: false } | { retry: true, delay: number }
}
```

Native agent is m2a, providerID native, model ID is configured model.

## Complete Promise fixture

```ts
import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const directory = "/ABSOLUTE/SYNTHETIC/TEMP"

export default Plugin.define({
  id: "fixture.retry.promise",
  async setup(ctx) {
    const control = { closing: false }
    const registration = await ctx.session.hook("retry", async (event) => {
      await appendFile(`${directory}/events.jsonl`, JSON.stringify({
        kind: "entered", location: ctx.location.directory, event,
      }) + "\n")
      while (!control.closing && await Bun.file(`${directory}/hold`).exists()
        && !await Bun.file(`${directory}/release`).exists()) {
        await Bun.sleep(10)
      }
      if (control.closing) return
      event.decision = { retry: true, delay: Number.NaN }
      await appendFile(`${directory}/events.jsonl`, JSON.stringify({
        kind: "mutated", sessionID: event.sessionID, attempt: event.attempt,
      }) + "\n")
    }, { providerID: "native" })
    return async () => {
      control.closing = true
      await registration.dispose()
      await appendFile(`${directory}/events.jsonl`,
        JSON.stringify({ kind: "cleanup" }) + "\n")
    }
  },
})
```

Use delay0 for ordinary retry; {retry:false} for veto. Promise hooks have no
cancellation-signal parameter. Awaited Promises do not automatically cancel.
Release held hooks before orderly disposal/reload; terminate process for crash
qualification. Finalizers are not promised after SIGKILL.

## Complete Effect fixture

```ts
import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const directory = "/ABSOLUTE/SYNTHETIC/TEMP"

export default Plugin.define({
  id: "fixture.retry.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.session.hook("retry", (event) => Effect.gen(function* () {
      yield* Effect.promise(() => appendFile(`${directory}/events.jsonl`,
        JSON.stringify({ kind: "entered", location: ctx.location.directory,
          event }) + "\n"))
      while ((yield* Effect.promise(() => Bun.file(`${directory}/hold`).exists()))
        && !(yield* Effect.promise(() => Bun.file(`${directory}/release`).exists()))) {
        yield* Effect.sleep("10 millis")
      }
      event.decision = { retry: true, delay: Number.NaN }
      yield* Effect.promise(() => appendFile(`${directory}/events.jsonl`,
        JSON.stringify({ kind: "mutated", sessionID: event.sessionID,
          attempt: event.attempt }) + "\n"))
    }).pipe(Effect.ensuring(Effect.promise(() =>
      appendFile(`${directory}/events.jsonl`, JSON.stringify({
        kind: "hook-exit", sessionID: event.sessionID, attempt: event.attempt,
      }) + "\n")))), { providerID: "native" })
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${directory}/events.jsonl`,
        JSON.stringify({ kind: "cleanup" }) + "\n")))
  }),
})
```

Effect sleep is interruptible; hook-exit records completion/interruption cleanup.
Use test-owned gates: create hold, await complete entered JSONL, inspect public
input, create release or kill for recovery. Bound waits and release orderly
hooks before host timeout. Await public disposal/reload completion before
asserting old registrations gone. Distinct dirs/IDs distinguish instances.

NaN originates INSIDE plugin, never JSON input; expected host reply delay:null.
Missing-delay runtime cases may use a JS fixture assigning {retry:true}; deliberate
fixture-only TS assertion is also permitted for invalid runtime values.

Host envelope/startup/handle operations: public M1A contract and clarifications,
M1C public contract/admission/public-fixtures/tester brief. Launch:
BIN bridge --bun ABS_BUN --host ABS_HOST. JSONL instance.open with mode, existing
absolute directory and absolute plugin paths returns result.instance. M3D public
schedule defines session.retry with this handle. No production/private imports,
debugger or SDK introspection permitted for these tests.
