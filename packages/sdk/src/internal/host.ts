export * as EmbeddedHost from "./host"

import { LocationServiceMap } from "@opencode/core/location-service-map"
import { Plugin } from "@opencode/core/plugin"
import { PluginHooks } from "@opencode/core/plugin/hooks"
import { Tool } from "@opencode/core/tool"
import type { Location } from "@opencode/schema/location"
import { SdkPlugins } from "@opencode/core/plugin/sdk"
import { SessionRestart } from "@opencode/core/session/execution/restart"
import { Session } from "@opencode/core/session"
import { SessionStore } from "@opencode/core/session/store"
import { Workspace } from "@opencode/core/workspace"
import { WorkspaceDriver } from "@opencode/core/workspace/driver"
import { createEmbeddedRoutes } from "@opencode/server/routes"
import type { ServerOptions } from "@opencode/server/options"
import type { LayerNode } from "@opencode/util/effect/layer-node"
import { Context, Effect, Layer, ManagedRuntime, Schema, Scope, Stream } from "effect"
import { GenerationOptions, LLMEvent, LLMResponse } from "@opencode/ai"
import type { GenerationOptionsFields } from "@opencode/ai"
import { request } from "@opencode/ai/llm"
import { Auth, LLMClient } from "@opencode/ai/route"
import type { StreamOptions } from "@opencode/ai/route"
import { RequestExecutor } from "@opencode/ai/route/executor"
import type { SessionCompaction, SessionContext } from "@opencode/plugin/effect/session"
import { HttpClientRequest, HttpClientResponse } from "effect/unstable/http"
import { HttpEffect, HttpRouter, HttpServer, HttpServerRequest } from "effect/unstable/http"
import { context, layer, type LogOptions } from "../logging"
import { OwnedFetch } from "./fetch"
import { SdkInstances } from "./instances"

export interface CreateOptions<R = never> extends Omit<ServerOptions, "hostname" | "port" | "password"> {
  readonly log?: LogOptions
  readonly workspaceProviders?: Readonly<Record<string, WorkspaceDriver.Interface>>
  readonly instances?: SdkInstances.Options<R>
}

export interface PreparedModelInput {
  readonly nativeSession: unknown
  readonly route: "openai-responses" | "xai-responses" | "openai-chat"
  readonly kind: "primary" | "compaction"
  readonly event: SessionContext
  readonly baseURL: string
  readonly headers: Record<string, string>
  readonly toolChoice?: "auto" | "none" | { readonly type: "tool"; readonly name: string }
}

export interface PreparedHttpInput {
  readonly nativeSession: unknown
  readonly scope: Pick<SessionContext, "sessionID" | "agent" | "model"> & { readonly kind: "primary" | "compaction" }
  readonly url: string
  readonly headers: Record<string, string>
  readonly body: string
}

const NativeSessionID = Schema.String.check(Schema.isMinLength(1)).pipe(Schema.brand("SessionID"))
// Native IDs predate the SDK's ses-prefixed IDs. Preserve their identity at this adapter boundary.
const NativeSessionInfo = Schema.Struct({ ...Session.Info.fields, id: NativeSessionID, parentID: Schema.optional(NativeSessionID) })
const NativeSessionRead = Context.Reference<{ readonly session: Session.Info; active: boolean } | undefined>("@opencode/sdk/NativeSessionRead", { defaultValue: () => undefined })

const withNativeSession = <A, E, R>(snapshot: unknown, effect: Effect.Effect<A, E, R>) => Effect.suspend(() => {
  const owner = { session: Schema.decodeUnknownSync(NativeSessionInfo)(snapshot), active: true }
  return effect.pipe(Effect.provideService(NativeSessionRead, owner), Effect.ensuring(Effect.sync(() => { owner.active = false })))
})

const transportFailure = (cause: unknown) => {
  const error = cause instanceof Error ? cause : undefined
  const nested = error?.cause
  const direct = error && "code" in error ? error.code : undefined
  const code = typeof direct === "string" ? direct : nested !== null && typeof nested === "object" && "code" in nested && typeof nested.code === "string" ? nested.code : undefined
  return { type: error?.name === "TimeoutError" || code === "ETIMEDOUT" || code === "ESOCKETTIMEDOUT" ? "provider.timeout" : "provider.transport", message: error?.message ?? String(cause), code }
}

const prepareNativeModel = (input: PreparedModelInput) => Effect.gen(function* () {
  const hooks = yield* PluginHooks.Service
  const draft = structuredClone(input.event)
  const known = new Map(Object.entries(draft.tools).map(([name, definition]) => [definition, name]))
  const shaped: SessionCompaction = input.kind === "compaction"
    ? yield* hooks.trigger("session", "compaction", draft)
    : yield* hooks.trigger("session", "context", draft)
  const tools = Object.fromEntries(Object.entries(shaped.tools).filter(([name, definition]) => known.has(definition) || Object.hasOwn(input.event.tools, name)))
  const changed = yield* hooks.trigger("session", "model.request", { sessionID: input.event.sessionID, agent: input.event.agent, model: input.event.model, kind: input.kind, baseURL: input.baseURL, headers: { ...input.headers } })
  return {
    ...(input.kind === "compaction" && shaped.result ? { result: { ...shaped.result, native: shaped.result.native ?? shaped.result.providerState } } : {}),
    event: { ...shaped, tools, messages: shaped.messages.map((message) => { const copy: typeof message & { metadata?: unknown } = { ...message }; delete copy.metadata; return copy }) },
    baseURL: changed.baseURL ?? input.baseURL,
    headers: changed.headers,
  }
})

/** Host hooks for embedding opencode on a non-default runtime profile. */
export interface EmbedOptions {
  readonly overrides?: LayerNode.Replacements
  /** Rust-owned hosts may expose one request's native Session read projection to hooks. */
  readonly nativeSessions?: boolean
}

export const create = Effect.fn("EmbeddedHost.create")(function* <R = never>(
  options: CreateOptions<R> = {},
  embed: EmbedOptions = {},
) {
  const { log, workspaceProviders, instances, ...server } = options
  const selector = instances ? SdkInstances.provide(instances, yield* Effect.context<R>()) : undefined
  const nativeReads = SessionStore.node.replace(SessionStore.node.mapLayer((original) =>
    Layer.effect(SessionStore.Service, Effect.gen(function* () {
      const store = yield* SessionStore.Service
      return SessionStore.Service.of({ ...store, get: (sessionID) => Effect.gen(function* () {
        const owner = yield* NativeSessionRead
        if (owner) return owner.active && owner.session.id === sessionID ? owner.session : undefined
        return yield* store.get(sessionID)
      }) })
    })).pipe(Layer.provide(original)),
  ))
  const overrides = [...(embed.overrides ?? []), ...(embed.nativeSessions ? [nativeReads] : [])]
  const runtime = ManagedRuntime.make(
    createEmbeddedRoutes(
      {
        ...server,
        app: { ...server.app, name: server.app?.name ?? "sdk" },
        database: { path: ":memory:", ...server.database },
      },
      workspaceProviders
        ? [...overrides, WorkspaceDriver.node.replace(WorkspaceDriver.registryNode(workspaceProviders))]
        : overrides,
      selector ? (replacements) => SdkInstances.node(selector, replacements) : undefined,
    ).pipe(Layer.provide(HttpServer.layerServices), Layer.provideMerge(layer(log))),
  )

  return yield* Effect.gen(function* () {
    const services = yield* runtime.contextEffect
    // The sweep is a no-op when nothing is suspended. ManagedRuntime owns the
    // fiber so recovery never delays startup but still stops with the host.
    runtime.runFork(Context.get(services, SessionRestart.Service).resumeSuspendedSessions)
    const handler = HttpEffect.toWebHandlerWith<never, HttpServerRequest.HttpServerRequest | Scope.Scope>(
      context(services),
    )(Context.get(services, HttpRouter.HttpRouter).asHttpEffect())
    const transport = OwnedFetch.make(handler, runtime.dispose)

    return {
      runtime,
      fetch: transport.fetch,
      plugins: Context.get(services, SdkPlugins.Service),
      sessions: Context.get(services, Session.Service),
      workspace: Context.get(services, Workspace.Service),
      bridge: {
        modelPrepare: (input: PreparedModelInput, options: { readonly location: Location.Ref }) =>
          withNativeSession(input.nativeSession, prepareNativeModel(input)).pipe(Effect.provide(LocationServiceMap.Service.get(options.location)), Effect.provide(services)),
        modelHttp: (input: PreparedHttpInput, options: { readonly location: Location.Ref }) =>
          withNativeSession(input.nativeSession, Effect.acquireUseRelease(
            Effect.sync(() => new AbortController()),
            (controller) => Effect.gen(function* () {
              const hooks = yield* PluginHooks.Service
              const before = yield* hooks.trigger("session", "http.request", { ...input.scope, request: new Request(input.url, { method: "POST", headers: input.headers, body: input.body }) })
              const request = new Request(before.request, { signal: AbortSignal.any([before.request.signal, controller.signal]) })
              const fetched = yield* Effect.tryPromise({ try: () => fetch(request), catch: transportFailure }).pipe(Effect.result)
              if (fetched._tag === "Failure") return { failure: fetched.failure }
              const after = yield* hooks.trigger("session", "http.response", { ...input.scope, request, response: fetched.success })
              const source = after.response.body
              const body = yield* (source
                ? Stream.fromReadableStream({ evaluate: () => source, onError: transportFailure }).pipe(Stream.decodeText, Stream.mkString)
                : Effect.succeed("")).pipe(Effect.result)
              if (body._tag === "Failure") return { failure: body.failure }
              return { status: after.response.status, headers: Object.fromEntries(after.response.headers), body: body.success }
            }),
            (controller) => Effect.sync(() => controller.abort()),
          )).pipe(Effect.provide(LocationServiceMap.Service.get(options.location)), Effect.provide(services)),
        modelExecute: (input: PreparedModelInput, options: { readonly location: Location.Ref }) =>
          withNativeSession(input.nativeSession, Effect.gen(function* () {
            const prepared = yield* prepareNativeModel(input)
            const hooks = yield* PluginHooks.Service
            const { configure } = input.route === "xai-responses"
              ? yield* Effect.promise(() => import("@opencode/ai/providers/xai"))
              : yield* Effect.promise(() => import("@opencode/ai/providers/openai"))
            const provider = configure({ baseURL: prepared.baseURL, auth: Auth.none })
            const model = input.route === "openai-chat" ? provider.chat(input.event.model.id) : provider.responses(input.event.model.id)
            const keys = new Set(Object.keys(GenerationOptions.fields))
            const generation = Object.fromEntries(Object.entries(prepared.event.options).filter(([key]) => keys.has(key))) as GenerationOptionsFields
            const providerOptions = Object.fromEntries(Object.entries(prepared.event.options).filter(([key]) => !keys.has(key)))
            const base = request({
              model,
              system: prepared.event.system,
              messages: prepared.event.messages,
              tools: Object.entries(prepared.event.tools).map(([name, definition]) => ({ name, description: definition.description, inputSchema: definition.input })),
              generation,
              toolChoice: input.toolChoice,
              providerOptions,
              http: { headers: prepared.headers },
              cache: "none",
            })
            const scope = { sessionID: input.event.sessionID, agent: input.event.agent, model: input.event.model, kind: input.kind }
            const http: StreamOptions["http"] = (req, handler) => Effect.gen(function* () {
              const original = yield* HttpClientRequest.toWeb(req)
              const before = yield* hooks.trigger("session", "http.request", { ...scope, request: original })
              const sent = before.request === original
                ? HttpClientRequest.setBody(HttpClientRequest.fromWeb(original), req.body)
                : before.request.body
                  ? HttpClientRequest.bodyUint8Array(
                      HttpClientRequest.fromWeb(before.request),
                      new Uint8Array(yield* Effect.promise(() => before.request.clone().arrayBuffer())),
                      before.request.headers.get("content-type") ?? undefined,
                    )
                  : HttpClientRequest.fromWeb(before.request)
              const response = yield* handler(sent)
              const after = yield* hooks.trigger("session", "http.response", {
                ...scope, request: before.request,
                response: new Response([204,205,304].includes(response.status) ? null : yield* Stream.toReadableStreamEffect(response.stream), { status: response.status, headers: response.headers }),
              })
              return HttpClientResponse.fromWeb(sent, after.response)
            }).pipe(Effect.mapError((cause) => cause instanceof Error ? cause : new Error(String(cause))))
            const state = { value: LLMResponse.empty() }
            const streamed = yield* LLMClient.stream(base, { http }).pipe(
              Stream.runForEach((event) => Effect.sync(() => { state.value = LLMResponse.reduce(state.value, event) })),
              Effect.match({
                onSuccess: () => ({ completed: true as const }),
                onFailure: (error) => ({ completed: false as const, error: { type: `provider.${error.reason._tag}`, message: error.reason.message, status: error.reason.http?.status, classification: "classification" in error.reason ? error.reason.classification : undefined } }),
              }),
            )
            const content = LLMResponse.text({ events: state.value.events })
            const toolActivity = state.value.events.some((event) => LLMEvent.is.toolInputStart(event) || LLMEvent.is.toolInputDelta(event) || LLMEvent.is.toolInputEnd(event) || LLMEvent.is.toolInputError(event) || LLMEvent.is.toolCall(event))
            if (!streamed.completed) return { ...streamed, content, calls: [], toolActivity }
            const result = LLMResponse.complete(state.value)
            if (!result) return { completed: false, content, calls: [], toolActivity, error: { type: "provider.Transport", message: "Provider stream ended without a terminal event", classification: "incomplete-stream" } }
            return {
              completed: true,
              content: result.text,
              calls: result.toolCalls.filter((part) => !part.providerExecuted).map((part) => ({ id: part.id, type: "function", function: { name: part.name, arguments: JSON.stringify(part.input) } })),
              usage: result.usage,
              provenance: { model: prepared.event.model, agent: prepared.event.agent },
            }
          })).pipe(
            Effect.provide(LLMClient.layer.pipe(Layer.provide(RequestExecutor.fetchLayer))),
            Effect.provide(LocationServiceMap.Service.get(options.location)), Effect.provide(services),
          ),
        modelRequest: (event: PluginHooks.Domains["session"]["model.request"], input: { readonly location: Location.Ref }) =>
          Effect.gen(function* () {
            const hooks = yield* PluginHooks.Service
            return yield* hooks.trigger("session", "model.request", event)
          }).pipe(Effect.provide(LocationServiceMap.Service.get(input.location)), Effect.provide(services)),
        retry: (event: PluginHooks.Domains["session"]["retry"], input: { readonly location: Location.Ref }) =>
          Effect.gen(function* () {
            const plugins = yield* Plugin.Service
            yield* plugins.awaitActivation
            const hooks = yield* PluginHooks.Service
            return yield* hooks.trigger("session", "retry", event)
          }).pipe(Effect.provide(LocationServiceMap.Service.get(input.location)), Effect.provide(services)),
        executeTool: (input: Parameters<Tool.Snapshot["execute"]>[0], options: { readonly location: Location.Ref }) =>
          Effect.gen(function* () {
            const plugins = yield* Plugin.Service
            yield* plugins.awaitActivation
            if (input.call.name !== "echo") return yield* Effect.die(new Error("Unsupported bridge tool"))
            const tools = yield* Tool.Service
            const snapshot = yield* tools.snapshot()
            return yield* snapshot.execute({
              ...input,
              definitions: new Map(snapshot.definitions.filter((tool) => tool.name === "echo").map((tool) => [tool.name, tool])),
            })
          }).pipe(Effect.provide(LocationServiceMap.Service.get(options.location)), Effect.provide(services)),
      },
      close: transport.close,
    }
  }).pipe(Effect.onError(() => runtime.disposeEffect))
})

export type Interface = Effect.Success<ReturnType<typeof create>>
