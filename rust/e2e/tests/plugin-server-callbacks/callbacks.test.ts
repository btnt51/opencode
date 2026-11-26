import { expect } from "bun:test"
import { Effect } from "effect"
import { AISDK } from "@opencode/core/aisdk"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginHooks } from "@opencode/core/plugin/hooks"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Session } from "@opencode/core/session"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const test = testEffect(PluginTestLayer).live
const sessionID = "ses_sc6"
const generated = {
  text: "SC generated",
  tokens: { input: 2, output: 3, reasoning: 0, cache: { read: 0, write: 0 } },
  cost: 0,
}
const model = {
  id: "sc-model",
  modelID: "sc-model",
  providerID: "sc-provider",
  name: "sc-model",
  capabilities: { tools: true, input: ["text", "image"], output: ["text"] },
  variants: [],
  time: { released: 0 },
  cost: [],
  status: "active",
  enabled: true,
  limit: { context: 200000, output: 32000 },
}

function hostWithSession(plugins: Plugin.Service, calls: unknown[]) {
  return Effect.gen(function* () {
    const real = yield* Session.Service
    return yield* PluginHost.make(plugins, "fixture.sc6").pipe(
      Effect.provideService(Session.Service, {
        ...real,
        command: (input) => Effect.sync(() => {
          calls.push({ method: "command", input })
        }),
        generate: (input) => Effect.sync(() => {
          calls.push({ method: "generate", input })
          return generated
        }),
      }),
    )
  })
}

test("Effect plugin callbacks preserve mutations and stop after disposal", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const calls: unknown[] = []
    const ctx = yield* hostWithSession(plugins, calls)
    const hooks = yield* PluginHooks.Service
    expect(yield* ctx.session.command({ sessionID, name: "sc-command", text: "SC arguments", delivery: "queue" })).toBeUndefined()
    expect(yield* ctx.session.generate({ sessionID, prompt: "SC summarize" })).toEqual(generated)
    expect(yield* ctx.experimental.terminal.read({ sessionID: "ses_sc6_empty", lines: 10 })).toBeNull()

    const sessionCount = { value: 0 }
    const sessionRegistration = yield* ctx.session.hook("fork", (event) => Effect.sync(() => {
      sessionCount.value++
      expect(event.sessionID).toBe(sessionID)
    }))
    const forkEvent = { sessionID }
    expect(yield* hooks.trigger("session", "fork", forkEvent)).toEqual(forkEvent)
    yield* sessionRegistration.dispose
    yield* hooks.trigger("session", "fork", { sessionID })
    expect(sessionCount.value).toBe(1)

    const permissionCount = { value: 0 }
    const permissionRegistration = yield* ctx.permission.hook("evaluate", (event) => Effect.sync(() => {
      permissionCount.value++
      event.effect = "allow"
    }))
    const permissionEvent = { sessionID, action: "deploy", resources: ["fixture"], effect: "ask" }
    expect(yield* hooks.trigger("permission", "evaluate", permissionEvent)).toMatchObject({ effect: "allow" })
    yield* permissionRegistration.dispose
    yield* hooks.trigger("permission", "evaluate", { sessionID, action: "deploy", resources: ["fixture"], effect: "ask" })
    expect(permissionCount.value).toBe(1)

    const toolCount = { value: 0 }
    const toolRegistration = yield* ctx.tool.hook("execute.before", (event) => Effect.sync(() => {
      toolCount.value++
      event.input = { text: "after" }
    }))
    const toolEvent = { tool: "sc.echo", sessionID, agent: "build", messageID: "msg_sc6", id: "call_sc6", input: { text: "before" } }
    expect(yield* hooks.trigger("tool", "execute.before", toolEvent)).toMatchObject({ input: { text: "after" } })
    yield* toolRegistration.dispose
    yield* hooks.trigger("tool", "execute.before", { ...toolEvent, input: { text: "before" } })
    expect(toolCount.value).toBe(1)

    const sdkCount = { value: 0 }
    const sdkRegistration = yield* ctx.aisdk.hook("sdk", (event) => Effect.sync(() => {
      sdkCount.value++
      event.sdk = { fixture: "sc6" }
    }))
    const aisdk = yield* AISDK.Service
    expect((yield* aisdk.runSDK({ model, package: "sc-package", options: {} })).sdk).toEqual({ fixture: "sc6" })
    yield* sdkRegistration.dispose
    expect((yield* aisdk.runSDK({ model, package: "sc-package", options: {} })).sdk).toBeUndefined()
    expect(sdkCount.value).toBe(1)
    expect(calls).toHaveLength(2)
    expect(calls[0]).toMatchObject({
      method: "command",
      input: { sessionID, command: "sc-command", text: "SC arguments", delivery: "queue" },
    })
    expect(calls[1]).toEqual({ method: "generate", input: { sessionID, prompt: "SC summarize" } })
  }),
)

test("Promise plugin callbacks preserve mutations and stop after disposal", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const calls: unknown[] = []
    const host = yield* hostWithSession(plugins, calls)
    const environment = yield* Effect.context()
    const runWithEnvironment = Effect.runPromiseWith(environment)
    const registrations: Array<{ dispose(): Promise<void> }> = []
    const counts = { session: 0, permission: 0, tool: 0, sdk: 0 }
    yield* PluginPromise.fromPromise({
      id: "fixture.sc6.promise",
      async setup(ctx) {
        expect(await ctx.session.command({ sessionID, name: "sc-command", text: "SC arguments", delivery: "queue" })).toBeUndefined()
        expect(await ctx.session.generate({ sessionID, prompt: "SC summarize" })).toEqual(generated)
        expect(await ctx.experimental.terminal.read({ sessionID: "ses_sc6_empty", lines: 10 })).toBeNull()
        const sessionHook = await ctx.session.hook("fork", (event) => runWithEnvironment(Effect.sync(() => {
          counts.session++
          expect(event.sessionID).toBe(sessionID)
        })))
        const permissionHook = await ctx.permission.hook("evaluate", (event) => runWithEnvironment(Effect.sync(() => {
          counts.permission++
          event.effect = "allow"
        })))
        const toolHook = await ctx.tool.hook("execute.before", (event) => runWithEnvironment(Effect.sync(() => {
          counts.tool++
          event.input = { text: "after" }
        })))
        const sdkHook = await ctx.aisdk.hook("sdk", (event) => runWithEnvironment(Effect.sync(() => {
          counts.sdk++
          event.sdk = { fixture: "sc6" }
        })))
        registrations.push(sessionHook, permissionHook, toolHook, sdkHook)
      },
    }).effect(host)

    const hooks = yield* PluginHooks.Service
    expect(yield* hooks.trigger("session", "fork", { sessionID })).toEqual({ sessionID })
    expect(yield* hooks.trigger("permission", "evaluate", { sessionID, action: "deploy", resources: ["fixture"], effect: "ask" })).toMatchObject({ effect: "allow" })
    expect(yield* hooks.trigger("tool", "execute.before", { tool: "sc.echo", sessionID, agent: "build", messageID: "msg_sc6", id: "call_sc6", input: { text: "before" } })).toMatchObject({ input: { text: "after" } })
    const aisdk = yield* AISDK.Service
    expect((yield* aisdk.runSDK({ model, package: "sc-package", options: {} })).sdk).toEqual({ fixture: "sc6" })
    yield* Effect.promise(() => Promise.all(registrations.map((registration) => registration.dispose())))
    const freshSessionEvent = { sessionID }
    expect(yield* hooks.trigger("session", "fork", freshSessionEvent)).toEqual(freshSessionEvent)
    const freshPermissionEvent = { sessionID, action: "deploy", resources: ["fixture"], effect: "ask" }
    expect(yield* hooks.trigger("permission", "evaluate", freshPermissionEvent)).toEqual(freshPermissionEvent)
    const freshToolEvent = { tool: "sc.echo", sessionID, agent: "build", messageID: "msg_sc6", id: "call_sc6", input: { text: "before" } }
    expect(yield* hooks.trigger("tool", "execute.before", freshToolEvent)).toEqual(freshToolEvent)
    expect((yield* aisdk.runSDK({ model, package: "sc-package", options: {} })).sdk).toBeUndefined()
    expect(counts).toEqual({ session: 1, permission: 1, tool: 1, sdk: 1 })
    expect(calls).toHaveLength(2)
    expect(calls[0]).toMatchObject({
      method: "command",
      input: { sessionID, command: "sc-command", text: "SC arguments", delivery: "queue" },
    })
    expect(calls[1]).toEqual({ method: "generate", input: { sessionID, prompt: "SC summarize" } })
  }),
)
