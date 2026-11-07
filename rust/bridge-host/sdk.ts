import { legacy } from "./legacy"
import type { Plugin } from "@opencode/plugin/promise/plugin"
import type { Context } from "@opencode/plugin/effect/plugin"
import type { Effect, Scope } from "effect"
type EffectPlugin = {
  readonly id: string
  readonly effect: (context: Context) => Effect.Effect<void, never, Scope.Scope>
}

export type Active = {
  close: () => Promise<void>
  list: () => Promise<unknown>
  call: (rpcID: string, method: string, input: unknown, signal: AbortSignal) => Promise<unknown>
}
type Reverse = (method: string, instance?: string, input?: unknown) => Promise<unknown>
const reserved = "opencode.bridge.state"
const names = ["INVALID_REQUEST", "LIMIT_EXCEEDED", "INVALID_HANDLE", "TIMEOUT"] as const
async function ready(
  list: () => Promise<{ data: readonly { id?: string; state: { status: string; error?: string } }[] }>,
  ids: string[],
  signal: AbortSignal,
) {
  while (true) {
    signal.throwIfAborted()
    const state = await list()
    if (state.data.some((plugin) => plugin.state.status === "failed")) throw new Error("Plugin activation failed")
    if (ids.every((id) => state.data.some((plugin) => plugin.id === id && plugin.state.status === "active"))) return
    await Bun.sleep(10)
  }
}
export async function createSDK(
  mode: "promise" | "effect" | "legacy",
  directory: string,
  paths: string[],
  temporary: string,
  instance: string | undefined,
  reverse: Reverse,
  signal: AbortSignal,
  own: (close: () => Promise<void>) => void,
): Promise<Active> {
  const options = {
    database: { path: ":memory:" },
    config: { directory: temporary, project: false, content: "{}" },
    models: { fetch: false },
    fs: { filewatcher: false, fff: false },
  }
  const location = { directory }
  const { pathToFileURL } = await import("node:url")
  const plugins: unknown[] = []
  const invocations = new Map<string, AbortSignal>()
  for (const path of paths) {
    signal.throwIfAborted()
    plugins.push((await import(pathToFileURL(path).href)).default)
  }
  signal.throwIfAborted()
  if (instance && plugins.some((plugin) => (plugin as { id: string }).id === reserved))
    throw new Error("Reserved plugin")
  if (mode === "legacy") plugins.splice(0, plugins.length, legacy([...plugins], directory, invocations))
  if (mode === "promise" || mode === "legacy") {
    const { OpenCode } = await import("@opencode/sdk")
    const sdk = await OpenCode.create(options)
    const cleanups: (() => Promise<void>)[] = []
    const running = new Set<Promise<unknown>>()
    const setups = new Set<Promise<unknown>>()
    let closing: Promise<void> | undefined
    const close = () =>
      (closing ??= (async () => {
        await Promise.allSettled(setups)
        const results = await Promise.allSettled(cleanups.toReversed().map((cleanup) => cleanup()))
        await Promise.allSettled(running)
        const teardown = await Promise.allSettled([sdk.close()])
        if ([...results, ...teardown].some((result) => result.status === "rejected"))
          throw new Error("SDK cleanup failed")
      })())
    own(close)
    try {
      signal.throwIfAborted()
      const errors = { INVALID_REQUEST: {}, LIMIT_EXCEEDED: {}, INVALID_HANDLE: {}, TIMEOUT: {} }
      const definition = {
        id: reserved,
        methods: { get: { input: {}, output: {}, errors }, put: { input: {}, output: {}, errors } },
        events: {},
      }
      if (instance)
        await sdk.plugin({
          id: reserved,
          async setup(ctx) {
            await ctx.rpc.register(definition, {
              get: async (input, context) => {
                try {
                  return await reverse("kv.get", instance, input)
                } catch (error) {
                  const code = names.find((code) => code === (error as { code: string }).code) ?? "INVALID_REQUEST"
                  return context.error(code, code, null)
                }
              },
              put: async (input, context) => {
                try {
                  return await reverse("kv.put", instance, input)
                } catch (error) {
                  const code = names.find((code) => code === (error as { code: string }).code) ?? "INVALID_REQUEST"
                  return context.error(code, code, null)
                }
              },
            })
          },
        })
      for (const value of plugins) {
        const plugin = value as Plugin
        await sdk.plugin(
          !instance && mode !== "legacy"
            ? plugin
            : {
                ...plugin,
                async setup(ctx) {
                  const rpc: typeof ctx.rpc = Object.assign(
                    (...args: Parameters<typeof ctx.rpc>) => ctx.rpc(...args),
                    ctx.rpc,
                    {
                      register: ((definition, handlers) => {
                        if (definition.id === reserved) return Promise.reject(new Error("Reserved RPC"))
                        const tracked = Object.fromEntries(
                          Object.entries(handlers).map(([name, callback]) => [
                            name,
                            async (...args: Parameters<typeof callback>) => {
                              const work = callback(...args)
                              running.add(work)
                              try {
                                return await work
                              } finally {
                                running.delete(work)
                              }
                            },
                          ]),
                        ) as typeof handlers
                        return ctx.rpc.register(definition, tracked)
                      }) as typeof ctx.rpc.register,
                    },
                  )
                  signal.throwIfAborted()
                  const setup = Promise.resolve(plugin.setup({ ...ctx, rpc }))
                  setups.add(setup)
                  const cleanup = await setup
                  setups.delete(setup)
                  let finished = false
                  const dispose = async () => {
                    if (finished) return
                    finished = true
                    await cleanup?.()
                  }
                  cleanups.push(dispose)
                  return dispose
                },
              },
        )
      }
      await ready(
        () => sdk.plugin.list({ location }),
        [...(instance ? [reserved] : []), ...plugins.map((plugin) => (plugin as Plugin).id)],
        signal,
      )
      return {
        close,
        list: () => sdk.agent.list({ location }),
        async call(rpcID, method, input, signal) {
          const invocation = crypto.randomUUID()
          if (mode === "legacy") invocations.set(invocation, signal)
          try {
            return await sdk
              .rpc({ id: rpcID, methods: { [method]: { input: {}, output: {} } }, events: {} })
              [
                method
              ](mode === "legacy" && method === "execute" && input !== null && typeof input === "object" && !Array.isArray(input) ? { ...input, bridgeInvocation: invocation } : input, { location, signal })
          } finally {
            invocations.delete(invocation)
          }
        },
      }
    } catch (error) {
      await close()
      throw error
    }
  }
  const { Effect, Exit, Scope, Schema } = await import("effect")
  const { OpenCode } = await import("@opencode/sdk/effect")
  const scope = await Effect.runPromise(Scope.make())
  const pluginScopes: Scope.Closeable[] = []
  let closing: Promise<void> | undefined
  const close = () =>
    (closing ??= (async () => {
      for (const pluginScope of pluginScopes.toReversed()) await Effect.runPromise(Scope.close(pluginScope, Exit.void))
      await Effect.runPromise(Scope.close(scope, Exit.void))
    })())
  own(close)
  try {
    signal.throwIfAborted()
    const sdk = await Effect.runPromise(OpenCode.create(options).pipe(Scope.provide(scope)), { signal })
    signal.throwIfAborted()
    const errors = {
      INVALID_REQUEST: Schema.Unknown,
      LIMIT_EXCEEDED: Schema.Unknown,
      INVALID_HANDLE: Schema.Unknown,
      TIMEOUT: Schema.Unknown,
    }
    const definition = {
      id: reserved,
      methods: {
        get: { input: Schema.Unknown, output: Schema.Unknown, errors },
        put: { input: Schema.Unknown, output: Schema.Unknown, errors },
      },
      events: {},
    }
    if (instance)
      await Effect.runPromise(
        sdk.plugin({
          id: reserved,
          effect: (ctx) =>
            ctx.rpc
              .register(definition, {
                get: (input, context) =>
                  Effect.tryPromise({
                    try: () => reverse("kv.get", instance, input),
                    catch: (error) => {
                      const code = names.find((code) => code === (error as { code: string }).code) ?? "INVALID_REQUEST"
                      return context.error(code, code, null)
                    },
                  }),
                put: (input, context) =>
                  Effect.tryPromise({
                    try: () => reverse("kv.put", instance, input),
                    catch: (error) => {
                      const code = names.find((code) => code === (error as { code: string }).code) ?? "INVALID_REQUEST"
                      return context.error(code, code, null)
                    },
                  }),
              })
              .pipe(Effect.orDie, Effect.asVoid),
        }),
      )
    for (const value of plugins) {
      const plugin = value as EffectPlugin
      await Effect.runPromise(
        sdk.plugin(
          !instance
            ? plugin
            : {
                ...plugin,
                effect: (ctx) =>
                  Effect.gen(function* () {
                    if (signal.aborted) return yield* Effect.die(signal.reason)
                    const pluginScope = yield* Scope.make()
                    pluginScopes.push(pluginScope)
                    const rpc: typeof ctx.rpc = Object.assign(
                      (...args: Parameters<typeof ctx.rpc>) => ctx.rpc(...args),
                      ctx.rpc,
                      {
                        register: ((definition, handlers) => {
                          if (definition.id === reserved) return Effect.die(new Error("Reserved RPC"))
                          return ctx.rpc.register(definition, handlers)
                        }) as typeof ctx.rpc.register,
                      },
                    )
                    return yield* plugin.effect({ ...ctx, rpc }).pipe(Scope.provide(pluginScope))
                  }),
              },
        ),
      )
    }
    await ready(
      () => Effect.runPromise(sdk.plugin.list({ location })),
      [...(instance ? [reserved] : []), ...plugins.map((plugin) => (plugin as EffectPlugin).id)],
      signal,
    )
    return {
      close,
      list: () => Effect.runPromise(sdk.agent.list({ location })),
      call: (rpcID, method, input, signal) =>
        Effect.runPromise(
          sdk
            .rpc({ id: rpcID, methods: { [method]: { input: Schema.Unknown, output: Schema.Unknown } }, events: {} })
            [method](input, { location }),
          { signal },
        ),
    }
  } catch (error) {
    await close()
    throw error
  }
}
