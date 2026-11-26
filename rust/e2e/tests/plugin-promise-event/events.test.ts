import { expect } from "bun:test"
import { Bus } from "@opencode/core/bus"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Rpc } from "@opencode/core/rpc"
import { Effect } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const it = testEffect(PluginTestLayer)

it.live("Promise event subscription receives its matching public RPC bus event", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, "fixture.promise-event")
    const effectContext = yield* Effect.context()
    const abort = new AbortController()
    const nextTimeout = (milliseconds: number) => new Promise<undefined>((resolve) => setTimeout(resolve, milliseconds))

    yield* PluginPromise.fromPromise({
      id: "fixture.promise-event",
      async setup(ctx) {
        const iterator = ctx.event.subscribe({ types: ["rpc.test.ping"], signal: abort.signal })[Symbol.asyncIterator]()
        const publish = (type: string, data: { value: number }) =>
          Effect.runPromiseWith(effectContext)(
            Effect.gen(function* () {
              const bus = yield* Bus.Service
              yield* bus.publish(Rpc.eventDefinition(type), data)
            }),
          )

        try {
          let next = iterator.next()
          let ready = false
          for (let attempt = 0; attempt < 100 && !ready; attempt++) {
            await publish("rpc.test.ping", { value: 0 })
            const outcome = await Promise.race([next.then((result) => ({ result })), nextTimeout(10)])
            if (outcome === undefined) continue
            if (!outcome.result.done && outcome.result.value.type === "rpc.test.ping" && outcome.result.value.data.value === 0) {
              ready = true
              continue
            }
            next = iterator.next()
          }
          expect(ready).toBe(true)

          await publish("rpc.test.other", { value: 99 })
          await publish("rpc.test.ping", { value: 1 })

          let received: { type: string; data: { value: number } } | undefined
          for (let attempt = 0; attempt < 100 && !received; attempt++) {
            const outcome = await Promise.race([next.then((result) => ({ result })), nextTimeout(10)])
            if (outcome === undefined) continue
            if (outcome.result.done) break
            const event = outcome.result.value
            expect(event.type).toBe("rpc.test.ping")
            if (event.data.value === 1) received = event
            else next = iterator.next()
          }
          expect(received?.type).toBe("rpc.test.ping")
          expect(received?.data).toEqual({ value: 1 })
        } finally {
          abort.abort()
          await Promise.race([iterator.return?.(), nextTimeout(1000)])
        }
      },
    }).effect(host)
  }),
)
