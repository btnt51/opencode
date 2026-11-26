import { expect } from "bun:test"
import { Effect } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const test = testEffect(PluginTestLayer).live
const effectPluginID = "fixture.sc-server-registry-effect"
const promisePluginID = "fixture.sc-server-registry-promise"

const provider = { id: "sc-provider", name: "SC Provider", activation: "enabled", package: "" }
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

const vcsInfo = { branch: { current: "fixture", default: "main" } }
const vcsBase = { name: "main", ref: "refs/heads/main", source: "default" }
const branches = ["fixture", "main"]
const searchResult = { url: "https://example.invalid/result", content: "Fixture", time: {} }

test("Effect plugin host serves scoped server registry entries", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const serviceRegistry = yield* plugins.list()
    const ctx = yield* PluginHost.make(plugins, effectPluginID)

    yield* ctx.agent.transform((editor) => editor.update("sc-agent", (agent) => {
      agent.description = "SC seeded agent"
    }))
    const agents = (yield* ctx.agent.list()).data
    expect(agents.length).toBeGreaterThan(0)
    const agent = agents.find((entry) => entry.id === "sc-agent")
    expect(agent).toBeDefined()
    expect((yield* ctx.agent.get({ agentID: "sc-agent" })).data).toEqual(agent)

    yield* ctx.provider.transform((editor) => editor.add({ info: provider, models: [model] }))
    yield* ctx.model.transform((editor) => {
      editor.default.set("sc-provider", "sc-model")
    })
    expect((yield* ctx.provider.get({ providerID: "sc-provider" })).data).toMatchObject(provider)
    expect((yield* ctx.model.default()).data).toMatchObject({ providerID: "sc-provider", id: "sc-model" })

    const vcsCalls: unknown[] = []
    yield* ctx.vcs.transform((editor) => {
      editor.add({
        id: "sc-vcs",
        name: "SC VCS",
        info: (scope) => Effect.sync(() => {
          vcsCalls.push({ method: "info", scope })
          return vcsInfo
        }),
        base: (scope) => Effect.sync(() => {
          vcsCalls.push({ method: "base", scope })
          return vcsBase
        }),
        branches: (input) => Effect.sync(() => {
          vcsCalls.push({ method: "branches", input })
          return branches
        }),
        status: (scope) => Effect.sync(() => {
          vcsCalls.push({ method: "status", scope })
          return []
        }),
        diff: (input) => Effect.sync(() => {
          vcsCalls.push({ method: "diff", input })
          return []
        }),
      })
      editor.default.set("sc-vcs")
    })
    expect((yield* ctx.vcs.get()).data).toMatchObject({ branch: vcsInfo.branch })
    expect((yield* ctx.vcs.base()).data).toMatchObject(vcsBase)
    expect((yield* ctx.vcs.branch.list({ search: "fi", limit: 2 })).data).toEqual(branches)
    expect((yield* ctx.vcs.status()).data).toEqual([])
    expect((yield* ctx.vcs.diff({ mode: "working", context: 3 })).data).toEqual([])
    expect(vcsCalls).toContainEqual(
      expect.objectContaining({ method: "branches", input: expect.objectContaining({ search: "fi", limit: 2 }) }),
    )
    expect(vcsCalls).toContainEqual(
      expect.objectContaining({ method: "diff", input: expect.objectContaining({ mode: "working", context: 3 }) }),
    )

    const searchCalls: unknown[] = []
    yield* ctx.websearch.transform((editor) => editor.add({
      id: "sc-search",
      name: "SC Search",
      execute: (input) => Effect.sync(() => {
        searchCalls.push(input)
        return [searchResult]
      }),
    }))
    expect((yield* ctx.websearch.query({ providerID: "sc-search", query: "Fixture" })).data).toEqual({
      providerID: "sc-search",
      results: [searchResult],
    })
    expect(searchCalls).toEqual([{ query: "Fixture" }])

    expect((yield* ctx.plugin.list()).data).toEqual(serviceRegistry)
    let mcpCalls = 0
    const mcpRegistration = yield* ctx.mcp.transform(() => {
      mcpCalls++
    })
    yield* ctx.mcp.reload()
    expect((yield* ctx.mcp.list()).data).toEqual([])
    expect(mcpCalls).toBe(0)
    yield* mcpRegistration.dispose
    yield* ctx.mcp.reload()
    expect((yield* ctx.mcp.list()).data).toEqual([])
    expect(mcpCalls).toBe(0)

    const session = yield* ctx.session.create({ title: "SC registry session" })
    const directory = session.location.directory
    expect(directory).toBeTruthy()
    yield* ctx.session.move({ sessionID: session.id, directory })
    expect((yield* ctx.session.get({ sessionID: session.id })).location.directory).toBe(directory)
  }),
)

test("Promise plugin host serves scoped server registry entries", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const serviceRegistry = yield* plugins.list()
    const host = yield* PluginHost.make(plugins, promisePluginID)

    yield* PluginPromise.fromPromise({
      id: promisePluginID,
      async setup(ctx) {
        await ctx.agent.transform((editor) => editor.update("sc-agent", (agent) => {
          agent.description = "SC seeded agent"
        }))
        const agents = (await ctx.agent.list()).data
        expect(agents.length).toBeGreaterThan(0)
        const agent = agents.find((entry) => entry.id === "sc-agent")
        expect(agent).toBeDefined()
        expect((await ctx.agent.get({ agentID: "sc-agent" })).data).toEqual(agent)

        await ctx.provider.transform((editor) => editor.add({ info: provider, models: [model] }))
        await ctx.model.transform((editor) => {
          editor.default.set("sc-provider", "sc-model")
        })
        expect((await ctx.provider.get({ providerID: "sc-provider" })).data).toMatchObject(provider)
        expect((await ctx.model.default()).data).toMatchObject({ providerID: "sc-provider", id: "sc-model" })

        const vcsCalls: unknown[] = []
        await ctx.vcs.transform((editor) => {
          editor.add({
            id: "sc-vcs",
            name: "SC VCS",
            info: async (scope) => {
              vcsCalls.push({ method: "info", scope })
              return vcsInfo
            },
            base: async (scope) => {
              vcsCalls.push({ method: "base", scope })
              return vcsBase
            },
            branches: async (input) => {
              vcsCalls.push({ method: "branches", input })
              return branches
            },
            status: async (scope) => {
              vcsCalls.push({ method: "status", scope })
              return []
            },
            diff: async (input) => {
              vcsCalls.push({ method: "diff", input })
              return []
            },
          })
          editor.default.set("sc-vcs")
        })
        expect((await ctx.vcs.get()).data).toMatchObject({ branch: vcsInfo.branch })
        expect((await ctx.vcs.base()).data).toMatchObject(vcsBase)
        expect((await ctx.vcs.branch.list({ search: "fi", limit: 2 })).data).toEqual(branches)
        expect((await ctx.vcs.status()).data).toEqual([])
        expect((await ctx.vcs.diff({ mode: "working", context: 3 })).data).toEqual([])
        expect(vcsCalls).toContainEqual(
          expect.objectContaining({ method: "branches", input: expect.objectContaining({ search: "fi", limit: 2 }) }),
        )
        expect(vcsCalls).toContainEqual(
          expect.objectContaining({ method: "diff", input: expect.objectContaining({ mode: "working", context: 3 }) }),
        )

        const searchCalls: unknown[] = []
        await ctx.websearch.transform((editor) => editor.add({
          id: "sc-search",
          name: "SC Search",
          execute: async (input) => {
            searchCalls.push(input)
            return [searchResult]
          },
        }))
        expect((await ctx.websearch.query({ providerID: "sc-search", query: "Fixture" })).data).toEqual({
          providerID: "sc-search",
          results: [searchResult],
        })
        expect(searchCalls).toEqual([{ query: "Fixture" }])

        expect((await ctx.plugin.list()).data).toEqual(serviceRegistry)
        let mcpCalls = 0
        const mcpRegistration = await ctx.mcp.transform(() => {
          mcpCalls++
        })
        await ctx.mcp.reload()
        expect((await ctx.mcp.list()).data).toEqual([])
        expect(mcpCalls).toBe(0)
        await mcpRegistration.dispose()
        await ctx.mcp.reload()
        expect((await ctx.mcp.list()).data).toEqual([])
        expect(mcpCalls).toBe(0)

        const session = await ctx.session.create({ title: "SC registry session" })
        const directory = session.location.directory
        expect(directory).toBeTruthy()
        await ctx.session.move({ sessionID: session.id, directory })
        expect((await ctx.session.get({ sessionID: session.id })).location.directory).toBe(directory)
      },
    }).effect(host)
  }),
)
