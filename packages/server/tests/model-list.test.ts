import { expect } from "bun:test"
import { SdkPlugins } from "@opencode/core/plugin/sdk"
import { Plugin } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { createRoutes } from "@opencode/server/routes"
import { Context, Effect, Layer, Schedule, Schema } from "effect"
import { FetchHttpClient, HttpClient, HttpClientRequest, HttpEffect, HttpRouter, HttpServer } from "effect/unstable/http"
import { tmpdirScoped } from "../../core/test/fixture/tmpdir"
import { it } from "../../core/test/lib/effect"

const providerID = Provider.ID.make("fixture-d49")
const model = (name: string, type: string, released: number) => ({
  ...Model.Info.default(providerID, Model.ID.make(name)),
  name, type, time: { released },
})
const chat = [
  { providerID, id: Model.ID.make("a"), type: "chat" },
  { providerID, id: Model.ID.make("z"), type: "chat" },
]
const image = [{ providerID, id: Model.ID.make("i"), type: "image" }]
const cases = [
  { types: undefined, expected: chat },
  { types: [], expected: chat },
  { types: ["image"], expected: image },
  { types: ["image", "chat", "image"], expected: [...image, ...chat] },
  { types: ["chat", "image"], expected: [...chat, ...image] },
  { types: ["unknown"], expected: [] },
]

it.live(
  "Promise and Effect clients preserve model type filters and group order over HTTP",
  () => Effect.gen(function* () {
    const tmp = yield* tmpdirScoped("opencode-model-list-")
    const context = yield* Layer.build(
      createRoutes({
        password: "secret",
        database: { path: ":memory:" },
        models: { fetch: false },
        fs: { filewatcher: false },
        config: { directory: tmp.path, project: false },
      }).pipe(Layer.provide(HttpServer.layerServices)),
    )
    const plugins = Context.get(context, SdkPlugins.Service)
    yield* plugins.register(
      Plugin.define({
        id: "fixture.model-list.d49",
        effect: (ctx) => Effect.gen(function* () {
          yield* ctx.provider.transform((editor) => {
            editor.list().forEach((record) => editor.remove(record.provider.id))
            editor.add({
              info: Schema.decodeUnknownSync(Provider.Info)({
                id: providerID, name: "D49", activation: "enabled", package: "",
              }),
              models: [model("z", "chat", 10), model("i", "image", 20), model("a", "chat", 30)],
            })
          })
        }).pipe(Effect.orDie),
      }),
    )
    const handle = Context.get(context, HttpRouter.HttpRouter)
      .asHttpEffect()
      .pipe(HttpEffect.toWebHandlerWith(context))
    const requests: string[] = []
    const handler = (request: Request) => {
      requests.push(`${request.method} ${new URL(request.url).pathname}`)
      return handle(request)
    }
    const server = yield* Effect.acquireRelease(
      Effect.sync(() => Bun.serve({ hostname: "127.0.0.1", port: 0, fetch: handler })),
      (server) => Effect.promise(() => server.stop(true)),
    )
    const baseUrl = server.url.origin
    const headers = { authorization: `Basic ${btoa("opencode:secret")}` }
    {
      const { OpenCode } = yield* Effect.promise(() => import("@opencode/client/promise"))
      const client = OpenCode.make({ baseUrl, headers })
      const location = { directory: tmp.path }
      yield* Effect.promise(() => client.model.list({ location })).pipe(
        Effect.filterOrFail((result) => result.data.some((item) => item.providerID === providerID)),
        Effect.retry(Schedule.spaced("10 millis")),
        Effect.timeout("5 seconds"),
      )
      requests.length = 0
      for (const entry of cases) {
        const input = entry.types ? { location, types: entry.types } : { location }
        const result = yield* Effect.promise(() => client.model.list(input))
        expect(result.location.directory).toBe(tmp.path)
        expect(result.data.map((item) => ({ providerID: item.providerID, id: item.id, type: item.type })))
          .toEqual(entry.expected)
      }
      expect(requests).toEqual(cases.map(() => "GET /api/model"))
    }
    {
      const { AbsolutePath, OpenCode } = yield* Effect.promise(() => import("@opencode/client/effect"))
      const location = { directory: AbsolutePath.make(tmp.path) }
      const http = yield* HttpClient.HttpClient
      const client = yield* OpenCode.make({ baseUrl }).pipe(
        Effect.provideService(HttpClient.HttpClient, HttpClient.mapRequest(http, HttpClientRequest.setHeaders(headers))),
      )
      requests.length = 0
      for (const entry of cases) {
        const input = entry.types ? { location, types: entry.types } : { location }
        const result = yield* client.model.list(input)
        expect(result.location.directory).toBe(location.directory)
        expect(result.data.map((item) => ({ providerID: item.providerID, id: item.id, type: item.type })))
          .toEqual(entry.expected)
      }
      expect(requests).toEqual(cases.map(() => "GET /api/model"))
    }
  }).pipe(Effect.provide(FetchHttpClient.layer)),
  15_000,
)
