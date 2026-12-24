import { expect } from "bun:test"
import { Deferred, Effect, Fiber } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const test = testEffect(PluginTestLayer).live

test("Effect agent transform and default restore after normal scope", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, "fixture.a15.original-scope")
    yield* ctx.agent.transform((editor) => {
      editor.update("a15-primary-first", (agent) => {
        agent.description = "A15 primary first"
      })
      editor.update("a15-primary-second", (agent) => {
        agent.description = "A15 primary second"
      })
      editor.default("a15-primary-first")
    })

    let temporaryCalls = 0
    let finalizers = 0
    yield* Effect.scoped(
      Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.sync(() => {
          finalizers += 1
        }))
        yield* ctx.agent.transform((editor) => {
          temporaryCalls += 1
          editor.update("a15-temporary", (agent) => {
            agent.description = "A15 temporary"
          })
          editor.default("a15-primary-second")
        })
        const inside = (yield* ctx.agent.list()).data
        expect(inside.some((agent) => agent.id === "a15-temporary")).toBe(true)
        expect(inside[0]?.id).toBe("a15-primary-second")
      }),
    )

    const callsAfterClose = temporaryCalls
    const after = (yield* ctx.agent.list()).data
    expect(finalizers).toBe(1)
    expect(after.some((agent) => agent.id === "a15-temporary")).toBe(false)
    expect(after[0]?.id).toBe("a15-primary-first")
    expect(after.some((agent) => agent.id === "a15-primary-second")).toBe(true)
    yield* ctx.agent.reload()
    const reloaded = (yield* ctx.agent.list()).data
    expect(temporaryCalls).toBe(callsAfterClose)
    expect(reloaded.some((agent) => agent.id === "a15-temporary")).toBe(false)
    expect(reloaded[0]?.id).toBe("a15-primary-first")
    expect(reloaded.some((agent) => agent.id === "a15-primary-second")).toBe(true)
  }),
)

test("Effect agent transform and default restore after failed and interrupted scopes", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, "fixture.a15.original-scope")
    yield* ctx.agent.transform((editor) => {
      editor.update("a15-primary-first", (agent) => {
        agent.description = "A15 primary first"
      })
      editor.update("a15-primary-second", (agent) => {
        agent.description = "A15 primary second"
      })
      editor.default("a15-primary-first")
    })

    let temporaryCalls = 0
    let finalizers = 0
    const failure = yield* Effect.flip(
      Effect.scoped(
        Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.sync(() => {
            finalizers += 1
          }))
          yield* ctx.agent.transform((editor) => {
            temporaryCalls += 1
            editor.update("a15-temporary", (agent) => {
              agent.description = "A15 temporary"
            })
            editor.default("a15-primary-second")
          })
          const inside = (yield* ctx.agent.list()).data
          expect(inside.some((agent) => agent.id === "a15-temporary")).toBe(true)
          expect(inside[0]?.id).toBe("a15-primary-second")
          return yield* Effect.fail(new Error("A15 observed scope failure"))
        }),
      ),
    )
    expect(failure.message).toBe("A15 observed scope failure")
    expect(finalizers).toBe(1)

    const callsAfterFailure = temporaryCalls
    const afterFailure = (yield* ctx.agent.list()).data
    expect(afterFailure.some((agent) => agent.id === "a15-temporary")).toBe(false)
    expect(afterFailure[0]?.id).toBe("a15-primary-first")
    expect(afterFailure.some((agent) => agent.id === "a15-primary-second")).toBe(true)
    yield* ctx.agent.reload()
    const reloadedAfterFailure = (yield* ctx.agent.list()).data
    expect(temporaryCalls).toBe(callsAfterFailure)
    expect(reloadedAfterFailure.some((agent) => agent.id === "a15-temporary")).toBe(false)
    expect(reloadedAfterFailure[0]?.id).toBe("a15-primary-first")
    expect(reloadedAfterFailure.some((agent) => agent.id === "a15-primary-second")).toBe(true)

    const registered = yield* Deferred.make<void>()
    const fiber = yield* Effect.forkChild(
      Effect.scoped(
        Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.sync(() => {
            finalizers += 1
          }))
          yield* ctx.agent.transform((editor) => {
            temporaryCalls += 1
            editor.update("a15-temporary", (agent) => {
              agent.description = "A15 temporary"
            })
            editor.default("a15-primary-second")
          })
          const inside = (yield* ctx.agent.list()).data
          expect(inside.some((agent) => agent.id === "a15-temporary")).toBe(true)
          expect(inside[0]?.id).toBe("a15-primary-second")
          yield* Deferred.succeed(registered, undefined)
          yield* Effect.never
        }),
      ),
    )
    yield* Deferred.await(registered)
    yield* Fiber.interrupt(fiber)
    expect(finalizers).toBe(2)

    const callsAfterInterrupt = temporaryCalls
    const afterInterrupt = (yield* ctx.agent.list()).data
    expect(afterInterrupt.some((agent) => agent.id === "a15-temporary")).toBe(false)
    expect(afterInterrupt[0]?.id).toBe("a15-primary-first")
    expect(afterInterrupt.some((agent) => agent.id === "a15-primary-second")).toBe(true)
    yield* ctx.agent.reload()
    const reloadedAfterInterrupt = (yield* ctx.agent.list()).data
    expect(temporaryCalls).toBe(callsAfterInterrupt)
    expect(reloadedAfterInterrupt.some((agent) => agent.id === "a15-temporary")).toBe(false)
    expect(reloadedAfterInterrupt[0]?.id).toBe("a15-primary-first")
    expect(reloadedAfterInterrupt.some((agent) => agent.id === "a15-primary-second")).toBe(true)
  }),
)
