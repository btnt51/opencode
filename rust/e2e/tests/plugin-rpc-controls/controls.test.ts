import { expect } from "bun:test"
import { Effect, Fiber, Schema, Stream } from "effect"
import { Rpc } from "@opencode/schema/rpc"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"
import { testEffect } from "../../../packages/core/test/lib/effect"

const test = testEffect(PluginTestLayer).live
const pluginID = "fixture.ed-controls"

const definition = Rpc.define({
  id: "ed.controls",
  methods: {},
  events: {
    changed: { schema: Schema.Struct({ value: Schema.Int }) },
  },
})

test("Effect RPC event controls emit typed events to a real stream", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, pluginID)
    const session = yield* ctx.session.create({ title: "ED controls Effect" })
    const registration = yield* ctx.rpc.register(definition, {})
    const received: Array<{ type: string; data: { value: number }; id: string; created: number; location: { directory: string } }> = []
    const source = ctx.rpc(definition).events.subscribe("changed").pipe(
      Stream.takeUntil((event) => event.data.value === 1),
      Stream.tap((event) => Effect.sync(() => received.push(event))),
    )
    const fiber = yield* source.pipe(Stream.runCollect, Effect.forkScoped({ startImmediately: true }))

    try {
      let ready = false
      for (let attempt = 0; attempt < 100 && !ready; attempt++) {
        expect(yield* registration.events.emit("changed", { value: 0 })).toBeUndefined()
        yield* Effect.sleep("10 millis")
        ready = received.some((event) => event.data.value === 0)
      }
      expect(ready).toBe(true)

      expect(yield* registration.events.emit("changed", { value: 1 })).toBeUndefined()
      yield* Fiber.join(fiber)

      const event = received.find((item) => item.data.value === 1)
      expect(event).toBeDefined()
      expect(event?.type).toBe("rpc.ed.controls.changed")
      expect(event?.data).toEqual({ value: 1 })
      expect(typeof event?.id).toBe("string")
      expect(event?.id.length).toBeGreaterThan(0)
      expect(Number.isFinite(event?.created)).toBe(true)
      expect(event?.location.directory).toBe(session.location.directory)
    } finally {
      yield* Fiber.interrupt(fiber)
      yield* registration.dispose
    }
  }),
)

test("Promise RPC event controls support handler cleanup and async iteration", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, pluginID)
    const effectContext = yield* Effect.context()
    const runWithEnvironment = Effect.runPromiseWith(effectContext)

    yield* PluginPromise.fromPromise({
      id: pluginID,
      async setup(ctx) {
        const session = await ctx.session.create({ title: "ED controls Promise" })
        const registration = await ctx.rpc.register(definition, {})
        const iterator = ctx.rpc(definition).events.subscribe("changed")[Symbol.asyncIterator]()
        const handlerValues: number[] = []
        const remove = ctx.rpc(definition).events.on("changed", (event) => {
          if (event.data.value !== 0) handlerValues.push(event.data.value)
        })
        const nextTimeout = (milliseconds: number) => new Promise<undefined>((resolve) => setTimeout(resolve, milliseconds))

        try {
          let next = iterator.next()
          let ready = false
          for (let attempt = 0; attempt < 100 && !ready; attempt++) {
            expect(await registration.events.emit("changed", { value: 0 })).toBeUndefined()
            const outcome = await Promise.race([next.then((result) => ({ result })), nextTimeout(10)])
            if (outcome === undefined) continue
            if (!outcome.result.done && outcome.result.value.data.value === 0) {
              ready = true
              continue
            }
            next = iterator.next()
          }
          expect(ready).toBe(true)
          expect(handlerValues).toEqual([])

          next = iterator.next()
          expect(await registration.events.emit("changed", { value: 1 })).toBeUndefined()
          const outcome = await Promise.race([next.then((result) => ({ result })), nextTimeout(1000)])
          expect(outcome).toBeDefined()
          expect(outcome?.result.done).toBe(false)
          const event = outcome?.result.value
          expect(event?.type).toBe("rpc.ed.controls.changed")
          expect(event?.data).toEqual({ value: 1 })
          expect(typeof event?.id).toBe("string")
          expect(event?.id.length).toBeGreaterThan(0)
          expect(Number.isFinite(event?.created)).toBe(true)
          expect(event?.location.directory).toBe(session.location.directory)
          expect(handlerValues).toEqual([1])

          remove()
          next = iterator.next()
          expect(await registration.events.emit("changed", { value: 2 })).toBeUndefined()
          const afterCleanup = await Promise.race([next.then((result) => ({ result })), nextTimeout(1000)])
          expect(afterCleanup).toBeDefined()
          expect(afterCleanup?.result.done).toBe(false)
          expect(afterCleanup?.result.value.data).toEqual({ value: 2 })
          expect(handlerValues).toEqual([1])
        } finally {
          remove()
          await Promise.race([iterator.return?.(), nextTimeout(1000)])
          await registration.dispose()
        }
      },
    }).effect(host)
  }),
)
