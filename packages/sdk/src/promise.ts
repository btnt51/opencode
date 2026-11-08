export * as PromiseSdk from "./promise"

import { OpenCode, type OpenCodeClient } from "@opencode/client"
import type { Plugin } from "@opencode/plugin"
import type { PluginHooks } from "@opencode/core/plugin/hooks"
import type { Tool } from "@opencode/core/tool"
import type { Location } from "@opencode/schema/location"
import { Session } from "@opencode/schema/session"
import { Effect, Schema } from "effect"
import { EmbeddedHost } from "./internal/host"

export interface InstanceConfiguration {
  readonly plugins: ReadonlyArray<Plugin.Plugin>
}

export interface InstanceOptions {
  /** Select a sharing key within the Session's current Location. Must not initialize plugins. */
  readonly key: (session: typeof Session.Info.Encoded) => string
  /** Reconstruct configuration on a cache miss, including after a host restart. */
  readonly configure: (key: string) => InstanceConfiguration | Promise<InstanceConfiguration>
}

export interface CreateOptions extends Omit<EmbeddedHost.CreateOptions, "workspaceProviders" | "instances"> {
  readonly plugins?: ReadonlyArray<Plugin.Plugin>
  readonly instances?: InstanceOptions
}

export type Interface = Omit<OpenCodeClient, "plugin"> & {
  readonly sessions: OpenCodeClient["session"]
  readonly events: OpenCodeClient["event"]
  readonly plugin: ((plugin: Plugin.Plugin) => Promise<void>) & OpenCodeClient["plugin"]
  readonly bridge: {
    readonly retry: (
      event: PluginHooks.Domains["session"]["retry"],
      options: { readonly location: Location.Ref; readonly signal?: AbortSignal },
    ) => Promise<PluginHooks.Domains["session"]["retry"]>
    readonly executeTool: (
      input: Parameters<Tool.Snapshot["execute"]>[0],
      options: { readonly location: Location.Ref; readonly signal?: AbortSignal },
    ) => Promise<Tool.NormalizedResult>
  }
  readonly close: () => Promise<void>
  readonly [Symbol.asyncDispose]: () => Promise<void>
}

export async function create(options: CreateOptions = {}, embed: EmbeddedHost.EmbedOptions = {}): Promise<Interface> {
  const { plugins, instances, ...hostOptions } = options
  const host = await Effect.runPromise(
    EmbeddedHost.create(
      {
        ...hostOptions,
        instances: instances
          ? {
              key: (session) => instances.key(Schema.encodeSync(Session.Info)(session)),
              configure: (key) =>
                Effect.gen(function* () {
                  const { PluginPromise } = yield* Effect.promise(() => import("@opencode/core/plugin/promise"))
                  const configuration = yield* Effect.tryPromise(async () => instances.configure(key))
                  return { plugins: configuration.plugins.map(PluginPromise.fromPromise) }
                }),
            }
          : undefined,
      },
      embed,
    ),
  )
  const client = OpenCode.make({ baseUrl: "http://opencode.local", fetch: host.fetch })
  const register = async (plugin: Plugin.Plugin) => {
    const { PluginPromise } = await import("@opencode/core/plugin/promise")
    return host.runtime.runPromise(host.plugins.register(PluginPromise.fromPromise(plugin)))
  }
  for (const plugin of plugins ?? []) await register(plugin)

  return {
    ...client,
    sessions: client.session,
    events: client.event,
    plugin: Object.assign(register, client.plugin),
    bridge: {
      retry: (event, options) => host.runtime.runPromise(host.bridge.retry(event, options), { signal: options.signal }),
      executeTool: (input, options) =>
        host.runtime.runPromise(host.bridge.executeTool(input, options), { signal: options.signal }),
    },
    close: host.close,
    [Symbol.asyncDispose]: host.close,
  }
}
