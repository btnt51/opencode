import { expect } from "bun:test"
import { Effect } from "effect"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginHooks } from "@opencode/core/plugin/hooks"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Tool } from "@opencode/schema/tool"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const test = testEffect(PluginTestLayer).live
const event = () => ({
  tool: "he.echo",
  sessionID: "ses_he",
  agent: "build",
  messageID: "msg_he",
  id: "call_he",
  input: { text: "before" },
})

test("Effect tool hooks preserve order, failure, mutation, and disposal", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, "fixture.he.effect")
    const hooks = yield* PluginHooks.Service
    const trace: string[] = []
    const a = yield* ctx.tool.hook("execute.before", (input) => Effect.sync(() => {
      trace.push("A")
      input.input = { text: "after" }
    }))
    const b = yield* ctx.tool.hook("execute.before", () => Effect.gen(function* () {
      trace.push("B")
      return yield* Effect.fail(new Tool.Error({ message: "HE stop" }))
    }))
    const c = yield* ctx.tool.hook("execute.before", () => Effect.sync(() => {
      trace.push("C")
    }))

    const first = event()
    const failure = yield* Effect.flip(hooks.trigger("tool", "execute.before", first))
    expect(failure).toBeInstanceOf(Tool.Error)
    expect(failure._tag).toBe("Tool.Error")
    expect(failure.message).toBe("HE stop")
    expect(trace).toEqual(["A", "B"])
    expect(first.input).toEqual({ text: "after" })

    yield* b.dispose
    trace.length = 0
    const second = event()
    expect(yield* hooks.trigger("tool", "execute.before", second)).toEqual(second)
    expect(trace).toEqual(["A", "C"])
    expect(second.input).toEqual({ text: "after" })

    yield* Effect.all([a.dispose, c.dispose], { discard: true })
    trace.length = 0
    const third = event()
    expect(yield* hooks.trigger("tool", "execute.before", third)).toEqual(third)
    expect(trace).toEqual([])
    expect(third.input).toEqual({ text: "before" })
  }),
)

test("Promise tool hooks preserve order, failure, mutation, and disposal", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, "fixture.he.promise")
    const hooks = yield* PluginHooks.Service
    const trace: string[] = []
    const registrations: Array<{ dispose(): Promise<void> }> = []
    yield* PluginPromise.fromPromise({
      id: "fixture.he.promise",
      async setup(ctx) {
        registrations.push(await ctx.tool.hook("execute.before", (input) => {
          trace.push("A")
          input.input = { text: "after" }
        }))
        registrations.push(await ctx.tool.hook("execute.before", async () => {
          trace.push("B")
          throw new Tool.Error({ message: "HE stop" })
        }))
        registrations.push(await ctx.tool.hook("execute.before", () => {
          trace.push("C")
        }))
      },
    }).effect(host)

    const first = event()
    const failure = yield* Effect.flip(hooks.trigger("tool", "execute.before", first))
    expect(failure).toBeInstanceOf(Tool.Error)
    expect(failure._tag).toBe("Tool.Error")
    expect(failure.message).toBe("HE stop")
    expect(trace).toEqual(["A", "B"])
    expect(first.input).toEqual({ text: "after" })

    yield* Effect.promise(() => registrations[1].dispose())
    trace.length = 0
    const second = event()
    expect(yield* hooks.trigger("tool", "execute.before", second)).toEqual(second)
    expect(trace).toEqual(["A", "C"])
    expect(second.input).toEqual({ text: "after" })

    yield* Effect.promise(() => Promise.all([registrations[0].dispose(), registrations[2].dispose()]).then(() => undefined))
    trace.length = 0
    const third = event()
    expect(yield* hooks.trigger("tool", "execute.before", third)).toEqual(third)
    expect(trace).toEqual([])
    expect(third.input).toEqual({ text: "before" })
  }),
)
