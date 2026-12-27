import type { ClaudeInput, claudeAgent } from "./claude-agent"
import type { VcsInput } from "./vcs"
import type { StorageScanOptions, StorageScanResult } from "@opencode/plugin/storage"
import { isAbsolute } from "node:path"
import type { PreparedHttpInput, PreparedModelInput } from "../../packages/sdk/src/internal/host"
import { retryResult } from "./retry"
import type { Credential } from "@opencode/schema/credential"
import type { Integration } from "@opencode/schema/integration"
import type { Location } from "@opencode/schema/location"
import type { Session } from "@opencode/schema/session"
import type { SessionMessage } from "@opencode/schema/session-message"
import type { Agent } from "@opencode/schema/agent"
import type { Tool } from "@opencode/schema/tool"
import type { ToolCallID } from "@opencode/ai/schema/ids"
import { legacy } from "./legacy"
import type { SessionModelRequest, SessionRetry } from "@opencode/plugin/effect/session"
import type { Plugin } from "@opencode/plugin/promise/plugin"
import type { AgentEditor } from "@opencode/plugin/effect/agent"
import type { Context } from "@opencode/plugin/effect/plugin"
import type { Effect, Scope, Schema } from "effect"
type EffectPlugin = {
  readonly id: string
  readonly effect: (context: Context) => Effect.Effect<void, never, Scope.Scope>
}

export type IntegrationInput =
  | { operation: "list" }
  | { operation: "remove"; credentialID: string }
  | { operation: "get"; integrationID: string }
  | { operation: "connect"; integrationID: string; methodID: string; label?: string }
  | { operation: "status"; integrationID: string; attemptID: string }
  | { operation: "complete"; integrationID: string; attemptID: string; code: string }

export type Active = {
  claude?: (input: ClaudeInput, signal: AbortSignal) => Promise<unknown>
  vcs?: (operation: "info" | "diff", input: VcsInput, signal: AbortSignal) => Promise<unknown>
  commands?: () => Promise<unknown>
  publicCall?: (rpcID: string, method: string, input: unknown, signal: AbortSignal) => Promise<unknown>
  pluginList?: () => Promise<unknown>
  integration?: (input: IntegrationInput, signal: AbortSignal) => Promise<unknown>
  close: () => Promise<void>
  list: () => Promise<unknown>
  skills?: (signal: AbortSignal) => Promise<unknown>
  modelPrepare?: (input: PreparedModelInput, signal: AbortSignal) => Promise<unknown>
  modelHttp?: (input: PreparedHttpInput, signal: AbortSignal) => Promise<unknown>
  modelExecute?: (input: PreparedModelInput, signal: AbortSignal) => Promise<unknown>
  modelRequest?: (event: SessionModelRequest, signal: AbortSignal) => Promise<unknown>
  retry: (event: SessionRetry, signal: AbortSignal) => Promise<unknown>
  call: (rpcID: string, method: string, input: unknown, signal: AbortSignal) => Promise<unknown>
}
type PluginSource = { type: "local"; path: string } | { type: "package"; target: string }
type SelectedSource = { id: string; source: PluginSource } | {
  source: PluginSource
  features: { server: true }
  state: { status: "failed"; error: string; ref: string }
}
type Reverse = (method: string, instance?: string, input?: unknown) => Promise<unknown>
function storageCalls(pluginID: string, instance: string | undefined, reverse: Reverse) {
  return {
    async get(key: string) {
      const result = (await reverse("storage.get", instance, { pluginID, key })) as {
        present: boolean
        value?: Schema.Json
      }
      return result.present ? result.value : undefined
    },
    async set(key: string, value: Schema.Json) {
      await reverse("storage.set", instance, { pluginID, key, value })
    },
    async remove(key: string) {
      await reverse("storage.remove", instance, { pluginID, key })
    },
    async scan(options: StorageScanOptions): Promise<StorageScanResult> {
      const limit = Number.isNaN(options.limit) ? 100 : Math.min(Math.max(Math.floor(options.limit ?? 100), 1), 1000)
      return (await reverse("storage.scan", instance, {
        pluginID,
        prefix: options.prefix,
        after: options.after,
        limit,
      })) as StorageScanResult
    },
  }
}

const reserved = "opencode.bridge.state"
const names = ["INVALID_REQUEST", "LIMIT_EXCEEDED", "INVALID_HANDLE", "TIMEOUT"] as const

async function pluginAgents() {
  const { Effect, Layer } = await import("effect")
  const { Agent } = await import("../../packages/core/src/agent")
  type Rules = ReturnType<AgentEditor["list"]>[number]["permissions"]
  // The Promise and Effect editors use different mutable types for branded IDs.
  type Editor<A> = Pick<AgentEditor, "default" | "remove"> & {
    list(): readonly A[]
    get(id: string): A | undefined
    update(id: string, change: (agent: A) => void): void
  }
  // A fresh object gets fresh defaults on every replay. Deleting its entry
  // records an explicit replacement, even if it contains a wildcard allow.
  const inherited = new WeakMap<Pick<Agent.Info, "permissions">, Rules>()
  const visible = <R extends Rules[number]>(rules: readonly R[], directories: Rules) => {
    const hidden = new Set(directories)
    return rules.filter((rule) => !hidden.delete(rule))
  }
  const containsInOrder = (rules: Rules, before: Agent.Info["permissions"]) => {
    let index = 0
    for (const rule of rules) {
      const prior = before[index]
      if (!prior) break
      if (rule.action === prior.action && rule.resource === prior.resource && rule.effect === prior.effect) index++
    }
    return index === before.length
  }

  // The retained SDK inserts an external-directory prompt after the wildcard
  // and four private path grants after the three read rules. Only a new agent
  // created by a V2 callback gets the 2.3.2 view of those defaults.
  const edit = <A extends { permissions: Rules }>(editor: Editor<A>, change: (editor: Editor<A>) => void) => {
    const snapshots = new Map<A, { rules: Rules; before: Agent.Info["permissions"]; directories: Rules }>()
    const expose = (agent: A, directories: Rules) => {
      // Start from the live rules so later SDK configuration is retained.
      const rules = visible(agent.permissions, directories)
      snapshots.set(agent, { rules, before: rules.map((rule) => ({ ...rule })), directories })
      agent.permissions = rules
    }
    for (const agent of editor.list()) {
      const directories = inherited.get(agent)
      if (directories) expose(agent, directories)
    }
    try {
      change({
        ...editor,
        update(id, update) {
          if (editor.get(id)) return editor.update(id, update)
          editor.update(id, (agent) => {
            // Separate only pristine SDK defaults, before any plugin rules exist.
            expose(agent, agent.permissions.filter((rule) => rule.action === "external_directory"))
            update(agent)
          })
        },
      })
    } finally {
      for (const [agent, snapshot] of snapshots) {
        // In-place edits and complete copies with insertions inherit the policy.
        if (agent.permissions !== snapshot.rules && !containsInOrder(agent.permissions, snapshot.before)) {
          inherited.delete(agent)
          continue
        }
        inherited.set(agent, snapshot.directories)
        const rules = agent.permissions.slice()
        const wildcard = rules.findIndex((rule) => rule.action === "*" && rule.resource === "*")
        // Last match wins. A changed wildcard or an explicit directory rule
        // after the default wildcard must take precedence over SDK path grants.
        const offset = rules[wildcard]?.effect === "allow" ? wildcard + 1 : 0
        rules.splice(offset, 0, ...snapshot.directories)
        agent.permissions = rules
      }
    }
  }

  // Project before the Promise adapter serializes the result. SDK execution
  // still uses the original resolve/select methods and the full ruleset.
  const read = (agent: Agent.Info) => {
    const directories = inherited.get(agent)
    return directories ? { ...agent, permissions: visible(agent.permissions, directories) } : agent
  }
  const replacement = Agent.node.replace(Agent.node.mapLayer((original) =>
    Layer.effect(Agent.Service, Effect.gen(function* () {
      const agents = yield* Agent.Service
      return Agent.Service.of({
        ...agents,
        get: (id) => agents.get(id).pipe(Effect.map((agent) => agent && read(agent))),
        list: () => agents.list().pipe(Effect.map((list) => list.map(read))),
      })
    })).pipe(Layer.provide(original)),
  ))
  return {
    replacement,
    promise: (plugin: Plugin): Plugin => ({
      ...plugin,
      setup: (ctx) => plugin.setup({
        ...ctx,
        agent: { ...ctx.agent, transform: (change) => ctx.agent.transform((editor) => edit(editor, change)) },
      }),
    }),
    effect: (plugin: EffectPlugin): EffectPlugin => ({
      ...plugin,
      effect: (ctx) => plugin.effect({
        ...ctx,
        agent: { ...ctx.agent, transform: (change) => ctx.agent.transform((editor) => edit(editor, change)) },
      }),
    }),
  }
}

async function ready(
  list: () => Promise<{ data: readonly { id?: string; state: { status: string; error?: string } }[] }>,
  ids: string[],
  signal: AbortSignal,
  partial = false,
) {
  while (true) {
    signal.throwIfAborted()
    const state = await list()
    if (!partial && state.data.some((plugin) => plugin.state.status === "failed")) throw new Error("Plugin activation failed")
    if (ids.every((id) => state.data.some((plugin) => plugin.id === id && (plugin.state.status === "active" || (partial && plugin.state.status === "failed"))))) return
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
  formatter?: { config: unknown; environment: Record<string, string> },
  packageRegistry?: string,
  nativeStorage = false,
  pluginOptions: Record<string, Record<string, unknown>> = {},
  credentialScope?: string,
  claudeExecutable?: string,
  claudeConfigDirectory?: string,
): Promise<Active> {
  if (formatter) {
    const { createFormatter } = await import("./formatter")
    return createFormatter(directory, temporary, formatter.config, formatter.environment, signal, own)
  }
  const options = {
    database: { path: ":memory:" },
    config: { directory: temporary, project: false, content: "{}" },
    models: { fetch: false },
    fs: { filewatcher: false, fff: false },
  }
  const location = { directory } as Location.Ref
  const { effectEcho, promiseEcho } = await import("./echo")
  const { loadPlugin } = await import("./plugin-target")
  const plugins: unknown[] = mode === "legacy" ? [] : [mode === "promise" ? promiseEcho : effectEcho]
  const invocations = new Map<string, AbortSignal>()
  const operations = new Set<Promise<unknown>>()
  const track = async <T>(work: Promise<T>) => {
    operations.add(work)
    try {
      return await work
    } finally {
      operations.delete(work)
    }
  }
  const sources = new Map<string, PluginSource>()
  const selected: SelectedSource[] = []
  const configured = new Map<string, Record<string, unknown>>()
  for (const path of paths) {
    signal.throwIfAborted()
    const source: PluginSource = isAbsolute(path) ? { type: "local", path } : { type: "package", target: path }
    const loaded = await loadPlugin(path, signal, temporary, packageRegistry).then(
      (plugin) => ({ ok: true as const, plugin }),
      (error: unknown) => ({ ok: false as const, error }),
    )
    if (!loaded.ok) {
      signal.throwIfAborted()
      // Application selections retain an inventory of actual source failures.
      // Direct bridge opens keep their existing all-or-fail contract.
      if (!instance || !nativeStorage) throw loaded.error
      selected.push({
        source,
        features: { server: true },
        state: {
          status: "failed",
          error: "Plugin failed to load",
          ref: `err_${crypto.randomUUID().replaceAll("-", "").slice(0, 8)}`,
        },
      })
      continue
    }
    const plugin = loaded.plugin
    plugins.push(plugin)
    const id = (plugin as { id: string }).id
    sources.set(id, source)
    selected.push({ id, source })
    if (Object.hasOwn(pluginOptions, path)) configured.set(id, pluginOptions[path])
  }
  const inventory = <T extends { readonly id?: string; readonly source?: { readonly type?: string } }>(loaded: readonly T[]) => {
    const decorated = loaded
      .filter(
        (plugin) =>
          !plugin.id?.startsWith("opencode.bridge.") || sources.has(plugin.id) || plugin.source?.type !== "sdk",
      )
      .map((plugin) =>
        plugin.id !== undefined && sources.has(plugin.id) ? { ...plugin, source: sources.get(plugin.id) } : plugin,
      )
    if (!instance || !nativeStorage) return decorated
    const chosen = selected.flatMap<unknown>((entry) => {
      if (!("id" in entry)) return [entry]
      const plugin = decorated.find((plugin) => plugin.id === entry.id)
      return plugin ? [{ ...plugin, source: entry.source }] : []
    })
    return [...decorated.filter((plugin) => plugin.id === undefined || !sources.has(plugin.id)), ...chosen]
  }
  signal.throwIfAborted()
  if (instance && plugins.some((plugin, index) => (plugin as { id: string }).id === reserved ||
    (index > 0 && (plugin as { id: string }).id === promiseEcho.id)))
    throw new Error("Reserved plugin")
  if (mode === "legacy") plugins.splice(0, plugins.length, legacy([...plugins], directory, invocations))
  const agents = mode !== "legacy" && paths.length ? await pluginAgents() : undefined
  if (mode === "promise" || mode === "legacy") {
    const sdk = await (async () => {
      if (agents) {
        const { PromiseSdk } = await import("../../packages/sdk/src/promise")
        return PromiseSdk.create(options, { overrides: [agents.replacement] })
      }
      const { OpenCode } = await import("@opencode/sdk")
      return OpenCode.create(options)
    })()
    const cleanups: (() => Promise<void>)[] = []
    const running = new Set<Promise<unknown>>()
    const retrying = new Set<Promise<unknown>>()
    const setups = new Set<Promise<unknown>>()
    let closing: Promise<void> | undefined
    const close = () =>
      (closing ??= (async () => {
        await Promise.allSettled(setups)
        await Promise.allSettled(operations)
        await Promise.allSettled(retrying)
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
        const plugin = agents ? agents.promise(value as Plugin) : value as Plugin
        await sdk.plugin(
          !instance && mode !== "legacy" && !configured.has(plugin.id)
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
                  const session: typeof ctx.session = {
                    ...ctx.session,
                    hook: ((name, callback, options) => ctx.session.hook(name, async (event) => {
                      if (name !== "retry") return callback(event)
                      const work = Promise.resolve().then(() => callback(event))
                      retrying.add(work)
                      try {
                        return await work
                      } finally {
                        retrying.delete(work)
                      }
                    }, options)) as typeof ctx.session.hook,
                  }
                  const storage = nativeStorage
                    ? { ...ctx.storage, ...storageCalls(plugin.id, instance, reverse) }
                    : ctx.storage
                  const setup = Promise.resolve(
                    plugin.setup({ ...ctx, rpc, session, storage, options: configured.get(plugin.id) ?? ctx.options }),
                  )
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
        pluginList: async () => inventory((await sdk.plugin.list({ location })).data),
        skills: async (signal) => {
          await ready(
            async () => ({
              data: (await sdk.plugin.list({ location })).data.filter((plugin) => plugin.id === "opencode.skill"),
            }),
            ["opencode.skill"],
            signal,
          )
          return skillSummaries(await sdk.skill.list({ location }))
        },
        async retry(event, signal) {
          try {
            return retryResult(await track(sdk.bridge.retry(event, { location, signal })))
          } finally {
            // Promise hooks have no signal argument. Interruption must still await their completion.
            await Promise.allSettled(retrying)
          }
        },
        async call(rpcID, method, input, signal) {
          if (mode !== "legacy" && rpcID === "opencode.bridge.legacyTools") {
            const execution = echoExecution(method, input)
            if (!execution) return [{ name: "echo", description: "Echo transformed text" }]
            return echoResult(await track(sdk.bridge.executeTool(execution, { location, signal })))
          }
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
  const commandNames = new Set<Set<string>>()
  const publicRpcs = new Set<{ id: string; call: (method: string, input: unknown) => Effect.Effect<unknown, unknown> }>()
  let claude: Awaited<ReturnType<typeof claudeAgent>> | undefined
  let closing: Promise<void> | undefined
  const close = () =>
    (closing ??= (async () => {
      await claude?.close()
      await Promise.allSettled(operations)
      for (const pluginScope of pluginScopes.toReversed()) await Effect.runPromise(Scope.close(pluginScope, Exit.void))
      await Effect.runPromise(Scope.close(scope, Exit.void))
    })())
  own(close)
  try {
    signal.throwIfAborted()
    const { nativeVcs } = await import("./vcs")
    const vcs = await nativeVcs(nativeStorage && instance && credentialScope
      ? (selected) => reverse("vcs.selection", instance, { selected })
      : undefined)
    const overrides = nativeStorage && instance && credentialScope
      ? [await (async () => {
          const { nativeCredentials } = await import("./credentials")
          return nativeCredentials(reverse, instance, credentialScope)
        })()]
      : []
    if (agents) overrides.push(agents.replacement)
    const sdk = await Effect.runPromise(OpenCode.create(options, { nativeSessions: true, overrides: [...overrides, vcs.replacement] }).pipe(Scope.provide(scope)), { signal })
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
    const failureBodies = new Map<string, { body?: string; message?: string }>()
    const { safeErrorBody } = await import("./provider-error")
    if (instance)
      await Effect.runPromise(
        sdk.plugin({
          id: reserved,
          effect: (ctx) => Effect.gen(function* () {
            yield* ctx.rpc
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
              .pipe(Effect.orDie, Effect.asVoid)
            yield* ctx.session.hook("http.response", (event) => Effect.gen(function* () {
              const capture = failureBodies.get(event.sessionID)
              if (!capture || event.response.ok) return
              const safe = yield* Effect.tryPromise({ try: () => safeErrorBody(event.request, event.response), catch: () => undefined }).pipe(Effect.orElseSucceed(() => undefined))
              if (safe) { capture.body = safe.body; capture.message = safe.message }
            }))
          }),
        }),
      )
    for (const value of plugins) {
      const plugin = agents ? agents.effect(value as EffectPlugin) : value as EffectPlugin
      await Effect.runPromise(
        sdk.plugin(
          !instance
            ? plugin
            : {
                ...plugin,
                effect: (ctx) =>
                  Effect.gen(function* () {
                    if (signal.aborted) return yield* Effect.die(signal.reason)
                    const parent = yield* Scope.Scope
                    const pluginScope = yield* Scope.fork(parent)
                    pluginScopes.push(pluginScope)
                    const rpc: typeof ctx.rpc = Object.assign(
                      (...args: Parameters<typeof ctx.rpc>) => ctx.rpc(...args),
                      ctx.rpc,
                      {
                        register: ((definition, handlers) => {
                          if (definition.id === reserved) return Effect.die(new Error("Reserved RPC"))
                          return ctx.rpc.register(definition, handlers).pipe(Effect.tap(() => {
                            if (!nativeStorage || !sources.has(plugin.id) || definition.id.startsWith("opencode.bridge.")) return Effect.void
                            const entry = {
                              id: definition.id,
                              call: (method: string, input: unknown) => Object.hasOwn(definition.methods, method)
                                ? ctx.rpc({ id: definition.id, methods: { [method]: { input: Schema.Unknown, output: Schema.Unknown } }, events: {} })[method](input)
                                : Effect.fail({ type: "rpc.method_not_found" }),
                            }
                            return Effect.acquireRelease(Effect.sync(() => { publicRpcs.add(entry) }), () => Effect.sync(() => { publicRpcs.delete(entry) }))
                          }))
                        }) as typeof ctx.rpc.register,
                      },
                    )
                    const command: typeof ctx.command = !nativeStorage || !sources.has(plugin.id) ? ctx.command : {
                      ...ctx.command,
                      transform: (change) => Effect.gen(function* () {
                        const names = yield* Effect.acquireRelease(
                          Effect.sync(() => { const names = new Set<string>(); commandNames.add(names); return names }),
                          (names) => Effect.sync(() => { commandNames.delete(names) }),
                        )
                        const registration = yield* ctx.command.transform((editor) => {
                          names.clear()
                          try {
                            change({ add: (definition) => { editor.add(definition); names.add(definition.name) } })
                          } catch (error) {
                            names.clear()
                            throw error
                          }
                        })
                        return { ...registration, dispose: registration.dispose.pipe(Effect.ensuring(Effect.sync(() => { commandNames.delete(names) }))) }
                      }),
                    }
                    const remote = nativeStorage ? storageCalls(plugin.id, instance, reverse) : undefined
                    const storage: typeof ctx.storage = remote
                      ? {
                          ...ctx.storage,
                          get: (key) => Effect.promise(() => remote.get(key)),
                          set: (key, value) => Effect.promise(() => remote.set(key, value)),
                          remove: (key) => Effect.promise(() => remote.remove(key)),
                          scan: (options) => Effect.promise(() => remote.scan(options)),
                        }
                      : ctx.storage
                    return yield* plugin
                      .effect({ ...ctx, rpc, command, storage, options: configured.get(plugin.id) ?? ctx.options })
                      .pipe(Scope.provide(pluginScope))
                  }),
              },
        ),
      )
    }
    await ready(
      () => Effect.runPromise(sdk.plugin.list({ location })),
      [...(instance ? [reserved] : []), ...plugins.map((plugin) => (plugin as EffectPlugin).id)],
      signal,
      !!instance && nativeStorage,
    )
    if (nativeStorage) {
      const { claudeAgent } = await import("./claude-agent")
      claude = await claudeAgent(directory, storageCalls("opencode.provider.claude-agent", instance, reverse), claudeExecutable, claudeConfigDirectory)
    }
    return {
      close,
      claude: claude ? (input, signal) => claude!.call(input, signal) : undefined,
      list: () => Effect.runPromise(sdk.agent.list({ location })),
      pluginList: async () => inventory((await Effect.runPromise(sdk.plugin.list({ location }))).data),
      commands: async () => {
        const commands = (await Effect.runPromise(sdk.command.list({ location }))).data
        const names = new Set([...commandNames].flatMap((names) => [...names]))
        return commands.filter((command) => names.has(command.name))
      },
      publicCall: async (rpcID, method, input, signal) => {
        const entry = [...publicRpcs].findLast((entry) => entry.id === rpcID)
        const unavailable = { ok: false, type: "rpc.unavailable", message: `RPC is unavailable: ${rpcID}` }
        if (!entry || rpcID.startsWith("opencode.bridge.")) return unavailable
        return Effect.runPromise(entry.call(method, input).pipe(Effect.match({
          onSuccess: (output) => ({ ok: true, output }),
          onFailure: (error: unknown) => {
            const type = object(error) && typeof error.type === "string" ? error.type : "rpc.internal"
            if (type === "rpc.unavailable") return unavailable
            return { ok: false, type: type === "rpc.method_not_found" ? type : "rpc.internal", message: type === "rpc.method_not_found" ? `Unknown RPC method: ${rpcID}.${method}` : "RPC call failed" }
          },
        })), { signal })
      },
      integration: (input, signal) =>
        track(
          (async () => {
            if (input.operation === "remove") {
              await Effect.runPromise(sdk.credential.remove({ credentialID: input.credentialID as Credential.ID }), { signal })
              return null
            }
            if (input.operation === "list")
              return (await Effect.runPromise(sdk.integration.list({ location }), { signal })).data
            const integrationID = input.integrationID as Integration.ID
            if (input.operation === "get")
              return await Effect.runPromise(
                sdk.integration.get({ location, integrationID }).pipe(
                  Effect.map((result) => result.data),
                  Effect.catchTag("IntegrationNotFoundError", (error) =>
                    Effect.succeed({
                      _tag: error._tag,
                      integrationID: error.integrationID,
                      message: error.message,
                    }),
                  ),
                ),
                { signal },
              )
            if (input.operation === "connect")
              return (
                await Effect.runPromise(
                  sdk.integration.oauth.connect({
                    location,
                    integrationID,
                    methodID: input.methodID as Integration.MethodID,
                    label: input.label,
                  }),
                  { signal },
                )
              ).data
            const attemptID = input.attemptID as Integration.AttemptID
            if (input.operation === "status")
              return (
                await Effect.runPromise(sdk.integration.oauth.status({ location, integrationID, attemptID }), {
                  signal,
                })
              ).data
            await Effect.runPromise(
              sdk.integration.oauth.complete({ location, integrationID, attemptID, code: input.code }),
              { signal },
            )
            return null
          })(),
        ),
      skills: async (signal) => {
        await ready(
          async () => ({
            data: (await Effect.runPromise(sdk.plugin.list({ location }))).data.filter(
              (plugin) => plugin.id === "opencode.skill",
            ),
          }),
          ["opencode.skill"],
          signal,
        )
        return skillSummaries(await Effect.runPromise(sdk.skill.list({ location })))
      },
      vcs: (operation, input, signal) => track(vcs.call(operation, input, signal)),
      modelPrepare: (input, signal) => track(Effect.runPromise(sdk.bridge.modelPrepare(input, { location }), { signal })),
      modelHttp: (input, signal) => track(Effect.runPromise(sdk.bridge.modelHttp(input, { location }), { signal })),
      modelExecute: (input, signal) => track((async () => {
        const capture: { body?: string; message?: string } | undefined = Reflect.get(input, "captureError") === true ? {} : undefined
        if (capture) failureBodies.set(input.event.sessionID, capture)
        try {
          const result = await Effect.runPromise(sdk.bridge.modelExecute(input, { location }), { signal })
          if (result.completed || !capture) return result
          return { ...result, error: { ...result.error, message: capture.message ?? "Provider request failed", ...(capture.body ? { response: { body: capture.body } } : {}) } }
        } finally {
          failureBodies.delete(input.event.sessionID)
        }
      })()),
      modelRequest: (event, signal) => {
        // Hook declarations exclude failures, but callbacks may resolve an integration's unknown error channel.
        const request: Effect.Effect<SessionModelRequest, unknown> = sdk.bridge.modelRequest(event, { location })
        return track(
          Effect.runPromise(
            request.pipe(
              Effect.catchIf(
                (error: unknown): error is { _tag: "Integration.Authorization"; message: string } =>
                  typeof error === "object" && error !== null && "_tag" in error &&
                  error._tag === "Integration.Authorization" && "message" in error && typeof error.message === "string",
                (error) => Effect.succeed({
                  authorizationError: {
                    type: "provider.auth",
                    // Never move credential-bearing diagnostics across the native/public boundary.
                    message: /\bbearer\s+\S+|\b(?:(?:access|refresh|id)[\s_-]*token|api[\s_-]*key|client[\s_-]*secret|password|access|refresh|token|authorization)\b["']?\s*[:=]\s*\S/i.test(error.message)
                      ? "Authorization failed"
                      : error.message,
                  },
                }),
              ),
            ),
            { signal },
          ),
        )
      },
      async retry(event, signal) {
        return retryResult(await track(Effect.runPromise(sdk.bridge.retry(event, { location }), { signal })))
      },
      async call(rpcID, method, input, signal) {
        if (rpcID === "opencode.bridge.legacyTools") {
          const execution = echoExecution(method, input)
          if (!execution) return [{ name: "echo", description: "Echo transformed text" }]
          return echoResult(await track(Effect.runPromise(sdk.bridge.executeTool(execution, { location }), { signal })))
        }
        return Effect.runPromise(
          sdk
            .rpc({ id: rpcID, methods: { [method]: { input: Schema.Unknown, output: Schema.Unknown } }, events: {} })
            [method](input, { location }),
          { signal },
        )
      },
    }
  } catch (error) {
    await close()
    throw error
  }
}

const object = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value)

function echoExecution(method: string, input: unknown) {
  if (method === "list" && object(input) && !Object.keys(input).length) return undefined
  if (method !== "execute" || !object(input) || input.name !== "echo" || !object(input.args) || !object(input.context))
    throw new Error("Invalid echo invocation")
  const context = input.context
  if (!["sessionID", "messageID", "agent", "callID"].every((key) => typeof context[key] === "string" && context[key].length))
    throw new Error("Invalid echo context")
  return {
    sessionID: context.sessionID as Session.ID,
    messageID: context.messageID as SessionMessage.ID,
    agent: context.agent as Agent.ID,
    call: { type: "tool-call" as const, id: context.callID as ToolCallID, name: "echo", input: input.args },
  }
}

function echoResult(result: { readonly content: readonly Tool.Content[]; readonly metadata?: Tool.Metadata }) {
  if (result.content.some((part) => part.type !== "text")) throw new Error("Unsupported echo content")
  return { content: result.content.flatMap((part) => part.type === "text" ? [part.text] : []).join(""), metadata: result.metadata ?? {} }
}

function skillSummaries(result: {
  readonly data: readonly {
    readonly id: string
    readonly name: string
    readonly description?: string
    readonly autoinvoke?: boolean
  }[]
}) {
  return {
    data: result.data
      .flatMap((skill) =>
        skill.description === undefined || skill.autoinvoke === false
          ? []
          : [{ id: skill.id, name: skill.name, description: skill.description }],
      )
      .toSorted((a, b) => a.id.localeCompare(b.id)),
  }
}
