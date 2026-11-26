import { expect } from "bun:test"
import { Mcp } from "@opencode/core/mcp/index"
import { McpPool } from "@opencode/core/mcp/pool"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Effect, Layer } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const poolLayer = Layer.succeed(
  McpPool.Service,
  McpPool.Service.of({
    connection() {
      throw new Error("unexpected connection for disabled fixture")
    },
  }),
)
const it = testEffect(PluginTestLayer)

const config = { type: "local" as const, command: ["/bin/false"], disabled: true }

it.live("Effect MCP editor updates disabled local server", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, "fixture.mcp.effect")
    const seed = yield* host.mcp.transform((editor) => {
      expect(editor.get("ed-local")).toBeUndefined()
      editor.set("ed-local", config)
      expect(editor.get("ed-local")).toEqual(config)
      expect(editor.list()).toContainEqual(["ed-local", config])
    })

    yield* waitForServer(host.mcp.list(), true)
    yield* host.mcp.reload()
    yield* waitForServer(host.mcp.list(), true)

    const update = yield* host.mcp.transform((editor) => {
      editor.update("ed-local", (cfg) => {
        cfg.codemode = false
      })
      expect(editor.get("ed-local")).toEqual({ ...config, codemode: false })
    })
    const remove = yield* host.mcp.transform((editor) => {
      editor.remove("ed-local")
      expect(editor.get("ed-local")).toBeUndefined()
      expect(editor.list().some(([name]) => name === "ed-local")).toBe(false)
    })

    yield* waitForServer(host.mcp.list(), false)
    yield* remove.dispose
    yield* waitForServer(host.mcp.list(), true)
    yield* update.dispose
    yield* seed.dispose
    yield* waitForServer(host.mcp.list(), false)
  }).pipe(Effect.provide(Mcp.layer().pipe(Layer.provide(poolLayer)))),
)

it.live("Promise MCP editor updates disabled local server", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, "fixture.mcp.promise")

    yield* PluginPromise.fromPromise({
      id: "fixture.mcp.promise",
      async setup(ctx) {
        const seed = await ctx.mcp.transform((editor) => {
          expect(editor.get("ed-local")).toBeUndefined()
          editor.set("ed-local", config)
          expect(editor.get("ed-local")).toEqual(config)
          expect(editor.list()).toContainEqual(["ed-local", config])
        })

        await waitForPromiseServer(ctx.mcp.list(), true)
        await ctx.mcp.reload()
        await waitForPromiseServer(ctx.mcp.list(), true)

        const update = await ctx.mcp.transform((editor) => {
          editor.update("ed-local", (cfg) => {
            cfg.codemode = false
          })
          expect(editor.get("ed-local")).toEqual({ ...config, codemode: false })
        })
        const remove = await ctx.mcp.transform((editor) => {
          editor.remove("ed-local")
          expect(editor.get("ed-local")).toBeUndefined()
          expect(editor.list().some(([name]) => name === "ed-local")).toBe(false)
        })

        await waitForPromiseServer(ctx.mcp.list(), false)
        await remove.dispose()
        await waitForPromiseServer(ctx.mcp.list(), true)
        await update.dispose()
        await seed.dispose()
        await waitForPromiseServer(ctx.mcp.list(), false)
      },
    }).effect(host)
  }).pipe(Effect.provide(Mcp.layer().pipe(Layer.provide(poolLayer)))),
)

function waitForServer(list: Effect.Effect<{ data: Array<{ name: string; status?: { status: string } }> }>, present: boolean) {
  return Effect.gen(function* () {
    for (let attempt = 0; attempt < 100; attempt++) {
      const result = yield* list
      const server = result.data.find((item) => item.name === "ed-local")
      if (present ? server?.status?.status === "disabled" : server === undefined) return
      yield* Effect.sleep("20 millis")
    }
    throw new Error(`MCP server listing did not reach expected ${present ? "disabled" : "absent"} state`)
  })
}

async function waitForPromiseServer(
  list: Promise<{ data: Array<{ name: string; status?: { status: string } }> }>,
  present: boolean,
) {
  for (let attempt = 0; attempt < 100; attempt++) {
    const result = await list
    const server = result.data.find((item) => item.name === "ed-local")
    if (present ? server?.status?.status === "disabled" : server === undefined) return
    await Bun.sleep(20)
  }
  throw new Error(`MCP server listing did not reach expected ${present ? "disabled" : "absent"} state`)
}
