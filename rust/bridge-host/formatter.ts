import type { Active } from "./sdk"
import type { Location } from "@opencode/schema/location"
import { isAbsolute } from "node:path"
import { OpenCode } from "@opencode/sdk/effect"
import { ConfigFormatter } from "../../packages/schema/src/config/formatter"
import { Formatter } from "../../packages/core/src/formatter"
import { ConfigFormatterPlugin } from "../../packages/core/src/config/plugin/formatter"
import { AppProcess } from "../../packages/util/src/process"
import { Context, Effect, Exit, Layer, Schema, Scope } from "effect"
import { ChildProcess } from "effect/unstable/process"

const rpcID = "opencode.bridge.formatter"
const configSchema = Schema.Struct({ formatter: ConfigFormatter.Info })

export async function createFormatter(
  directory: string,
  temporary: string,
  config: unknown,
  environment: Record<string, string>,
  signal: AbortSignal,
  own: (close: () => Promise<void>) => void,
): Promise<Active> {
  const configuration = Schema.decodeUnknownSync(configSchema)(config)
  const scope = await Effect.runPromise(Scope.make())
  const operations = new Set<Promise<unknown>>()
  let closing: Promise<void> | undefined
  const close = () =>
    (closing ??= (async () => {
      await Promise.allSettled(operations)
      await Effect.runPromise(Scope.close(scope, Exit.void))
    })())
  own(close)
  // Decorate only this dedicated instance's process service. Configured environment
  // overrides the captured invoking environment; the other SDK modes stay isolated.
  const inherited = (command: ChildProcess.Command): ChildProcess.Command => {
    if (command._tag === "PipedCommand")
      return ChildProcess.pipeTo(inherited(command.left), inherited(command.right), command.options)
    return ChildProcess.setEnv(
      command,
      Object.fromEntries(
        Object.entries({ ...environment, ...command.options.env }).filter(
          (entry): entry is [string, string] => entry[1] !== undefined,
        ),
      ),
    )
  }
  const processes = AppProcess.node.mapLayer((layer) =>
    Layer.effectContext(
      Effect.gen(function* () {
        const context = yield* Layer.build(layer)
        const service = Context.get(context, AppProcess.Service)
        return Context.add(context, AppProcess.Service, {
          ...service,
          run: (command, options) => service.run(inherited(command), options),
        })
      }),
    ),
  )
  let format: Formatter.Interface["file"] | undefined
  const formatters = Formatter.node.mapLayer((layer) =>
    Layer.effectContext(
      Effect.gen(function* () {
        const context = yield* Layer.build(layer)
        format = Context.get(context, Formatter.Service).file
        return context
      }),
    ),
  )
  try {
    const sdk = await Effect.runPromise(
      OpenCode.create(
        {
          database: { path: ":memory:" },
          config: { directory: temporary, project: false, content: JSON.stringify(configuration) },
          models: { fetch: false },
          fs: { filewatcher: false, fff: false },
        },
        { overrides: [AppProcess.node.replace(processes), Formatter.node.replace(formatters)] },
      ).pipe(Scope.provide(scope)),
      { signal },
    )
    const location = { directory } as Location.Ref
    await Effect.runPromise(
      sdk.plugin({
        id: rpcID,
        effect: (ctx) =>
          Effect.gen(function* () {
            yield* ctx.rpc
              .register(
                {
                  id: rpcID,
                  methods: {
                    file: {
                      input: Schema.Struct({ path: Schema.String }),
                      output: Schema.Struct({ formatted: Schema.Boolean }),
                    },
                  },
                  events: {},
                },
                {
                  file: (input) => {
                    if (!isAbsolute(input.path)) return Effect.die(new Error("Expected absolute formatter path"))
                    if (!format) return Effect.die(new Error("Formatter service is not ready"))
                    return format(input.path).pipe(Effect.map((formatted) => ({ formatted })))
                  },
                },
              )
              .pipe(Effect.orDie)
          }),
      }),
      { signal },
    )
    while (true) {
      signal.throwIfAborted()
      const plugins = await Effect.runPromise(sdk.plugin.list({ location }), { signal })
      if (plugins.data.some((plugin) => plugin.state.status === "failed"))
        throw new Error("Formatter plugin activation failed")
      if (
        [rpcID, ConfigFormatterPlugin.Plugin.id].every((id) =>
          plugins.data.some((plugin) => plugin.id === id && plugin.state.status === "active"),
        )
      )
        break
      await Bun.sleep(10)
    }
    return {
      close,
      list: () => Effect.runPromise(sdk.agent.list({ location })),
      retry: () => Promise.reject(new Error("Formatter instance does not handle retries")),
      async call(id, method, input, signal) {
        if (id !== rpcID || method !== "file") throw new Error("Unsupported formatter RPC")
        const operation = Effect.runPromise(
          sdk
            .rpc({
              id: rpcID,
              methods: {
                file: {
                  input: Schema.Struct({ path: Schema.String }),
                  output: Schema.Struct({ formatted: Schema.Boolean }),
                },
              },
              events: {},
            })
            .file(input as { path: string }, { location }),
          { signal },
        )
        operations.add(operation)
        try {
          return await operation
        } finally {
          operations.delete(operation)
        }
      },
    }
  } catch (error) {
    await close()
    throw error
  }
}
