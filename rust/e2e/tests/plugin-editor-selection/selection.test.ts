import { expect } from "bun:test"
import { Effect, Schema } from "effect"
import { Plugin } from "@opencode/core/plugin"
import { Artifact } from "@opencode/core/artifact"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Tool } from "@opencode/core/tool"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const it = testEffect(PluginTestLayer)

it.live("Effect plugin editor selects and removes public entries", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, "fixture.ed-effect")
    const artifacts = yield* Artifact.Service
    const tools = yield* Tool.Service

    const toolRegistration = yield* ctx.tool.transform((editor) => {
      editor.namespace({ name: "ed", description: "ED tools" })
      editor.add({
        name: "echo",
        description: "ED echo",
        input: Schema.Struct({ text: Schema.String }),
        options: { namespace: "ed" },
        execute: () => Effect.succeed({ content: "owned" }),
      })
      expect(editor.get("ed_echo")).toMatchObject({ id: "ed_echo", description: "ED echo" })
      expect(editor.list()).toContainEqual(expect.objectContaining({ id: "ed_echo" }))
      editor.update("ed_echo", (tool) => {
        tool.description = "ED changed"
      })
      expect(editor.get("ed_echo")).toMatchObject({ id: "ed_echo", description: "ED changed" })
    })
    const toolSnapshot = yield* tools.snapshot()
    expect(toolSnapshot.codeModeCatalog).toBeDefined()
    expect(toolSnapshot.codeModeCatalog.tools).toContainEqual(
      expect.objectContaining({ type: "namespace", name: "ed", description: "ED tools" }),
    )
    expect((yield* ctx.tool.list()).map((tool) => tool.id)).toContain("ed_echo")
    const toolRemoval = yield* ctx.tool.transform((editor) => editor.remove("ed_echo"))
    expect((yield* ctx.tool.list()).map((tool) => tool.id)).not.toContain("ed_echo")
    yield* toolRemoval.dispose
    expect((yield* ctx.tool.list()).map((tool) => tool.id)).toContain("ed_echo")
    yield* toolRegistration.dispose

    const vcsRegistration = yield* ctx.vcs.transform((editor) => {
      editor.add({
        id: "ed-vcs",
        name: "ED VCS",
        info: () => Effect.succeed({ branch: { current: "fixture", default: "main" } }),
        base: () => Effect.succeed({ name: "main", ref: "refs/heads/main", source: "default" }),
        branches: () => Effect.succeed(["fixture", "main"]),
        status: () => Effect.succeed([]),
        diff: () => Effect.succeed([]),
      })
      editor.default.set("ed-vcs")
        expect(editor.default.get()).toBe("ed-vcs")
    })
    expect((yield* ctx.vcs.get()).data).toMatchObject({ branch: { current: "fixture", default: "main" } })
    yield* vcsRegistration.dispose

    const searchBefore = yield* ctx.websearch.providers()
    const searchRegistration = yield* ctx.websearch.transform((editor) => {
      editor.add({
        id: "ed-search",
        name: "ED Search",
        execute: () => Effect.succeed([{ url: "https://example.invalid/ed", content: "ED result", time: {} }]),
      })
      editor.default.set(false)
      expect(editor.default.get()).toBe(false)
      editor.default.set("ed-search")
      expect(editor.default.get()).toBe("ed-search")
    })
    expect(yield* ctx.websearch.providers()).not.toEqual(searchBefore)
    yield* searchRegistration.dispose

    const artifactRegistration = yield* ctx.experimental.artifact.transform((editor) => {
      editor.add({
        id: "ed-artifact",
        name: "ED Artifact",
        capabilities: ["static"],
        prompt: "ED artifact prompt",
        create: () => Effect.succeed({}),
        read: () => Effect.succeed({}),
        update: () => Effect.succeed({}),
        delete: () => Effect.void,
      })
      editor.default.set("ed-artifact")
      expect(editor.default.get()).toBe("ed-artifact")
    })
    expect(yield* artifacts.prompts()).toMatchObject({
      defaultProvider: { id: "ed-artifact", name: "ED Artifact", prompt: "ED artifact prompt" },
    })
    yield* ctx.experimental.artifact.transform((editor) => {
      editor.default.set(undefined)
      expect(editor.default.get()).toBeUndefined()
    })
    yield* ctx.experimental.artifact.transform((editor) => editor.remove("ed-artifact"))
    const artifactPrompts = yield* artifacts.prompts()
    expect(artifactPrompts.defaultProvider.id).not.toBe("ed-artifact")
    expect(artifactPrompts.others.map((provider) => provider.id)).not.toContain("ed-artifact")
    yield* artifactRegistration.dispose
  }),
)

it.live("Promise plugin editor selects and removes public entries", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, "fixture.ed-promise")
    const effectContext = yield* Effect.context()
    const artifacts = yield* Artifact.Service
    const tools = yield* Tool.Service

    yield* PluginPromise.fromPromise({
      id: "fixture.ed-promise",
      async setup(ctx) {
        const toolRegistration = await ctx.tool.transform((editor) => {
          editor.namespace({ name: "ed", description: "ED tools" })
          editor.add({
            name: "echo",
            description: "ED echo",
            input: { type: "object", properties: { text: { type: "string" } }, required: ["text"] },
            options: { namespace: "ed" },
            execute: async () => ({ content: "owned" }),
          })
          expect(editor.get("ed_echo")).toMatchObject({ id: "ed_echo", description: "ED echo" })
          expect(editor.list()).toContainEqual(expect.objectContaining({ id: "ed_echo" }))
          editor.update("ed_echo", (tool) => {
            tool.description = "ED changed"
          })
          expect(editor.get("ed_echo")).toMatchObject({ id: "ed_echo", description: "ED changed" })
        })
        const toolSnapshot = await Effect.runPromiseWith(effectContext)(tools.snapshot())
        expect(toolSnapshot.codeModeCatalog).toBeDefined()
        expect(toolSnapshot.codeModeCatalog.tools).toContainEqual(
          expect.objectContaining({ type: "namespace", name: "ed", description: "ED tools" }),
        )
        expect((await ctx.tool.list()).map((tool) => tool.id)).toContain("ed_echo")
        const toolRemoval = await ctx.tool.transform((editor) => editor.remove("ed_echo"))
        expect((await ctx.tool.list()).map((tool) => tool.id)).not.toContain("ed_echo")
        await toolRemoval.dispose()
        expect((await ctx.tool.list()).map((tool) => tool.id)).toContain("ed_echo")
        await toolRegistration.dispose()

        const vcsRegistration = await ctx.vcs.transform((editor) => {
          editor.add({
            id: "ed-vcs",
            name: "ED VCS",
            info: async () => ({ branch: { current: "fixture", default: "main" } }),
            base: async () => ({ name: "main", ref: "refs/heads/main", source: "default" }),
            branches: async () => ["fixture", "main"],
            status: async () => [],
            diff: async () => [],
          })
          editor.default.set("ed-vcs")
          expect(editor.default.get()).toBe("ed-vcs")
        })
        expect((await ctx.vcs.get()).data).toMatchObject({ branch: { current: "fixture", default: "main" } })
        await vcsRegistration.dispose()

        const searchBefore = await ctx.websearch.providers()
        const searchRegistration = await ctx.websearch.transform((editor) => {
          editor.add({
            id: "ed-search",
            name: "ED Search",
            execute: async () => [{ url: "https://example.invalid/ed", content: "ED result", time: {} }],
          })
          editor.default.set(false)
          expect(editor.default.get()).toBe(false)
          editor.default.set("ed-search")
          expect(editor.default.get()).toBe("ed-search")
        })
        expect(await ctx.websearch.providers()).not.toEqual(searchBefore)
        await searchRegistration.dispose()

        const artifactRegistration = await ctx.experimental.artifact.transform((editor) => {
          editor.add({
            id: "ed-artifact",
            name: "ED Artifact",
            capabilities: ["static"],
            prompt: "ED artifact prompt",
            create: async () => ({}),
            read: async () => ({}),
            update: async () => ({}),
            delete: async () => {},
          })
          editor.default.set("ed-artifact")
          expect(editor.default.get()).toBe("ed-artifact")
        })
        const readPrompts = () => Effect.runPromiseWith(effectContext)(artifacts.prompts())
        expect(await readPrompts()).toMatchObject({
          defaultProvider: { id: "ed-artifact", name: "ED Artifact", prompt: "ED artifact prompt" },
        })
        await ctx.experimental.artifact.transform((editor) => {
          editor.default.set(undefined)
          expect(editor.default.get()).toBeUndefined()
        })
        await ctx.experimental.artifact.transform((editor) => editor.remove("ed-artifact"))
        const artifactPrompts = await readPrompts()
        expect(artifactPrompts.defaultProvider.id).not.toBe("ed-artifact")
        expect(artifactPrompts.others.map((provider) => provider.id)).not.toContain("ed-artifact")
        await artifactRegistration.dispose()
      },
    }).effect(host)
  }),
)
