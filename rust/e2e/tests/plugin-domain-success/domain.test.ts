import { expect } from "bun:test"
import { Cause, Effect } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Artifact } from "@opencode/core/artifact"

const it = testEffect(PluginTestLayer)

it.live("Effect domain transforms reload and dispose", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, "fixture.dc-effect")
    const artifacts = yield* Artifact.Service
    const failures: string[] = []
    const attempt = <A, E>(scope: string, effect: Effect.Effect<A, E>) =>
      Effect.catchCause(
        Effect.map(effect, () => undefined),
        (cause) =>
          Effect.sync(() => {
            const error = Cause.squash(cause)
            const message = error instanceof Error ? error.message : typeof error === "string" ? error : "operation failed"
            failures.push(`${scope}: ${message}`)
          }),
      )

    yield* attempt(
      "agent",
      Effect.gen(function* () {
        const before = yield* ctx.agent.list()
        const missing = `dc-missing-${crypto.randomUUID()}`
        let calls = 0
        const registration = yield* ctx.agent.transform((editor) => {
          calls++
          expect(editor.get(missing)).toBeUndefined()
          expect(Array.isArray(editor.list())).toBe(true)
        })
        expect(yield* ctx.agent.list()).toEqual(before)
        const previous = calls
        yield* ctx.agent.reload()
        expect(yield* ctx.agent.list()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.agent.reload()
        expect(yield* ctx.agent.list()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "provider",
      Effect.gen(function* () {
        const before = yield* ctx.provider.list()
        const missing = `dc-missing-${crypto.randomUUID()}`
        let calls = 0
        const registration = yield* ctx.provider.transform((editor) => {
          calls++
          expect(editor.get(missing)).toBeUndefined()
          expect(Array.isArray(editor.list())).toBe(true)
        })
        expect(yield* ctx.provider.list()).toEqual(before)
        const previous = calls
        yield* ctx.provider.reload()
        expect(yield* ctx.provider.list()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.provider.reload()
        expect(yield* ctx.provider.list()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "model",
      Effect.gen(function* () {
        const before = yield* ctx.model.list()
        let calls = 0
        const registration = yield* ctx.model.transform((editor) => {
          calls++
          expect(editor.get("dc-missing-provider", "dc-missing-model")).toBeUndefined()
          expect(Array.isArray(editor.list())).toBe(true)
        })
        expect(yield* ctx.model.list()).toEqual(before)
        const previous = calls
        yield* ctx.model.reload()
        expect(yield* ctx.model.list()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.model.reload()
        expect(yield* ctx.model.list()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "command",
      Effect.gen(function* () {
        let calls = 0
        const registration = yield* ctx.command.transform((editor) => {
          calls++
          editor.add({
            name: "dc-command",
            description: "fixture command",
            execute: () => Effect.void,
          })
        })
        const firstRead = yield* ctx.command.list()
        expect(firstRead.data.filter((item) => item.name === "dc-command")).toHaveLength(1)
        expect(firstRead.data.find((item) => item.name === "dc-command")).toMatchObject({
          name: "dc-command",
          description: "fixture command",
        })
        const previous = calls
        yield* ctx.command.reload()
        const reloaded = yield* ctx.command.list()
        expect(reloaded.data.filter((item) => item.name === "dc-command")).toHaveLength(1)
        expect(reloaded.data.find((item) => item.name === "dc-command")).toMatchObject({
          name: "dc-command",
          description: "fixture command",
        })
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.command.reload()
        expect((yield* ctx.command.list()).data.some((item) => item.name === "dc-command")).toBe(false)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "integration",
      Effect.gen(function* () {
        const before = yield* ctx.integration.list()
        const missing = `dc-missing-${crypto.randomUUID()}`
        let calls = 0
        const registration = yield* ctx.integration.transform((editor) => {
          calls++
          expect(editor.get(missing)).toBeUndefined()
          expect(Array.isArray(editor.list())).toBe(true)
        })
        expect(yield* ctx.integration.list()).toEqual(before)
        const previous = calls
        yield* ctx.integration.reload()
        expect(yield* ctx.integration.list()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.integration.reload()
        expect(yield* ctx.integration.list()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "reference",
      Effect.gen(function* () {
        const before = yield* ctx.reference.list()
        const missing = `dc-missing-${crypto.randomUUID()}`
        let calls = 0
        const registration = yield* ctx.reference.transform((editor) => {
          calls++
          expect(editor.get(missing)).toBeUndefined()
          expect(Array.isArray(editor.list())).toBe(true)
        })
        expect(yield* ctx.reference.list()).toEqual(before)
        const previous = calls
        yield* ctx.reference.reload()
        expect(yield* ctx.reference.list()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.reference.reload()
        expect(yield* ctx.reference.list()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "skill",
      Effect.gen(function* () {
        let calls = 0
        const registration = yield* ctx.skill.transform((editor) => {
          calls++
          expect(editor.get(`dc-missing-${crypto.randomUUID()}`)).toBeUndefined()
          expect(Array.isArray(editor.list())).toBe(true)
          editor.add({
            id: "dc-skill",
            name: "DC Skill",
            path: "/tmp/dc-skill/SKILL.md",
            content: "fixture content",
          })
        })
        const firstRead = yield* ctx.skill.list()
        expect(firstRead.data.filter((item) => item.name === "DC Skill")).toHaveLength(1)
        expect(firstRead.data.find((item) => item.name === "DC Skill")).toMatchObject({
          id: "dc-skill",
          name: "DC Skill",
          path: "/tmp/dc-skill/SKILL.md",
          content: "fixture content",
        })
        const previous = calls
        yield* ctx.skill.reload()
        const reloaded = yield* ctx.skill.list()
        expect(reloaded.data.filter((item) => item.name === "DC Skill")).toHaveLength(1)
        expect(reloaded.data.find((item) => item.name === "DC Skill")).toMatchObject({
          id: "dc-skill",
          name: "DC Skill",
          path: "/tmp/dc-skill/SKILL.md",
          content: "fixture content",
        })
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.skill.reload()
        expect((yield* ctx.skill.list()).data.some((item) => item.name === "DC Skill")).toBe(false)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "tool",
      Effect.gen(function* () {
        const before = yield* ctx.tool.list()
        const missing = `dc-missing-${crypto.randomUUID()}`
        let calls = 0
        const registration = yield* ctx.tool.transform((editor) => {
          calls++
          expect(editor.get(missing)).toBeUndefined()
          expect(Array.isArray(editor.list())).toBe(true)
        })
        expect(yield* ctx.tool.list()).toEqual(before)
        const previous = calls
        yield* ctx.tool.reload()
        expect(yield* ctx.tool.list()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.tool.reload()
        expect(yield* ctx.tool.list()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "vcs",
      Effect.gen(function* () {
        const before = yield* ctx.vcs.status()
        let calls = 0
        const registration = yield* ctx.vcs.transform(() => {
          calls++
        })
        expect(yield* ctx.vcs.status()).toEqual(before)
        const previous = calls
        yield* ctx.vcs.reload()
        expect(yield* ctx.vcs.status()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.vcs.reload()
        expect(yield* ctx.vcs.status()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "websearch",
      Effect.gen(function* () {
        const before = yield* ctx.websearch.providers()
        let calls = 0
        const registration = yield* ctx.websearch.transform(() => {
          calls++
        })
        expect(yield* ctx.websearch.providers()).toEqual(before)
        const previous = calls
        yield* ctx.websearch.reload()
        expect(yield* ctx.websearch.providers()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.websearch.reload()
        expect(yield* ctx.websearch.providers()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    yield* attempt(
      "experimental.artifact",
      Effect.gen(function* () {
        const before = yield* artifacts.prompts()
        let calls = 0
        const registration = yield* ctx.experimental.artifact.transform(() => {
          calls++
        })
        expect(yield* artifacts.prompts()).toEqual(before)
        const previous = calls
        yield* ctx.experimental.artifact.reload()
        expect(yield* artifacts.prompts()).toEqual(before)
        expect(calls).toBeGreaterThan(previous)
        const disposed = calls
        yield* registration.dispose
        yield* ctx.experimental.artifact.reload()
        expect(yield* artifacts.prompts()).toEqual(before)
        expect(calls).toBe(disposed)
      }),
    )

    expect(failures).toEqual([])
  }),
)

it.live("Promise domain transforms reload and dispose", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const effectContext = yield* PluginHost.make(plugins, "fixture.dc-promise")
    const artifacts = yield* Artifact.Service
    const env = yield* Effect.context<never>()
    const failures: string[] = []

    yield* PluginPromise.fromPromise({
      id: "fixture.dc-promise",
      async setup(ctx) {
        const attempt = async (scope: string, run: () => Promise<void>) => {
          try {
            await run()
          } catch (error) {
            const message = error instanceof Error ? error.message : typeof error === "string" ? error : "operation failed"
            failures.push(`${scope}: ${message}`)
          }
        }

        await attempt("agent", async () => {
          const before = await ctx.agent.list()
          const missing = `dc-missing-${crypto.randomUUID()}`
          let calls = 0
          const registration = await ctx.agent.transform((editor) => {
            calls++
            expect(editor.get(missing)).toBeUndefined()
            expect(Array.isArray(editor.list())).toBe(true)
          })
          expect(await ctx.agent.list()).toEqual(before)
          const previous = calls
          await ctx.agent.reload()
          expect(await ctx.agent.list()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.agent.reload()
          expect(await ctx.agent.list()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("provider", async () => {
          const before = await ctx.provider.list()
          const missing = `dc-missing-${crypto.randomUUID()}`
          let calls = 0
          const registration = await ctx.provider.transform((editor) => {
            calls++
            expect(editor.get(missing)).toBeUndefined()
            expect(Array.isArray(editor.list())).toBe(true)
          })
          expect(await ctx.provider.list()).toEqual(before)
          const previous = calls
          await ctx.provider.reload()
          expect(await ctx.provider.list()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.provider.reload()
          expect(await ctx.provider.list()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("model", async () => {
          const before = await ctx.model.list()
          let calls = 0
          const registration = await ctx.model.transform((editor) => {
            calls++
            expect(editor.get("dc-missing-provider", "dc-missing-model")).toBeUndefined()
            expect(Array.isArray(editor.list())).toBe(true)
          })
          expect(await ctx.model.list()).toEqual(before)
          const previous = calls
          await ctx.model.reload()
          expect(await ctx.model.list()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.model.reload()
          expect(await ctx.model.list()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("command", async () => {
          let calls = 0
          const registration = await ctx.command.transform((editor) => {
            calls++
            editor.add({
              name: "dc-command",
              description: "fixture command",
              execute: async () => {},
            })
          })
          const firstRead = await ctx.command.list()
          expect(firstRead.data.filter((item) => item.name === "dc-command")).toHaveLength(1)
          expect(firstRead.data.find((item) => item.name === "dc-command")).toMatchObject({
            name: "dc-command",
            description: "fixture command",
          })
          const previous = calls
          await ctx.command.reload()
          const reloaded = await ctx.command.list()
          expect(reloaded.data.filter((item) => item.name === "dc-command")).toHaveLength(1)
          expect(reloaded.data.find((item) => item.name === "dc-command")).toMatchObject({
            name: "dc-command",
            description: "fixture command",
          })
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.command.reload()
          expect((await ctx.command.list()).data.some((item) => item.name === "dc-command")).toBe(false)
          expect(calls).toBe(disposed)
        })

        await attempt("integration", async () => {
          const before = await ctx.integration.list()
          const missing = `dc-missing-${crypto.randomUUID()}`
          let calls = 0
          const registration = await ctx.integration.transform((editor) => {
            calls++
            expect(editor.get(missing)).toBeUndefined()
            expect(Array.isArray(editor.list())).toBe(true)
          })
          expect(await ctx.integration.list()).toEqual(before)
          const previous = calls
          await ctx.integration.reload()
          expect(await ctx.integration.list()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.integration.reload()
          expect(await ctx.integration.list()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("reference", async () => {
          const before = await ctx.reference.list()
          const missing = `dc-missing-${crypto.randomUUID()}`
          let calls = 0
          const registration = await ctx.reference.transform((editor) => {
            calls++
            expect(editor.get(missing)).toBeUndefined()
            expect(Array.isArray(editor.list())).toBe(true)
          })
          expect(await ctx.reference.list()).toEqual(before)
          const previous = calls
          await ctx.reference.reload()
          expect(await ctx.reference.list()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.reference.reload()
          expect(await ctx.reference.list()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("skill", async () => {
          let calls = 0
          const registration = await ctx.skill.transform((editor) => {
            calls++
            expect(editor.get(`dc-missing-${crypto.randomUUID()}`)).toBeUndefined()
            expect(Array.isArray(editor.list())).toBe(true)
            editor.add({
              id: "dc-skill",
              name: "DC Skill",
              path: "/tmp/dc-skill/SKILL.md",
              content: "fixture content",
            })
          })
          const firstRead = await ctx.skill.list()
          expect(firstRead.data.filter((item) => item.name === "DC Skill")).toHaveLength(1)
          expect(firstRead.data.find((item) => item.name === "DC Skill")).toMatchObject({
            id: "dc-skill",
            name: "DC Skill",
            path: "/tmp/dc-skill/SKILL.md",
            content: "fixture content",
          })
          const previous = calls
          await ctx.skill.reload()
          const reloaded = await ctx.skill.list()
          expect(reloaded.data.filter((item) => item.name === "DC Skill")).toHaveLength(1)
          expect(reloaded.data.find((item) => item.name === "DC Skill")).toMatchObject({
            id: "dc-skill",
            name: "DC Skill",
            path: "/tmp/dc-skill/SKILL.md",
            content: "fixture content",
          })
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.skill.reload()
          expect((await ctx.skill.list()).data.some((item) => item.name === "DC Skill")).toBe(false)
          expect(calls).toBe(disposed)
        })

        await attempt("tool", async () => {
          const before = await ctx.tool.list()
          const missing = `dc-missing-${crypto.randomUUID()}`
          let calls = 0
          const registration = await ctx.tool.transform((editor) => {
            calls++
            expect(editor.get(missing)).toBeUndefined()
            expect(Array.isArray(editor.list())).toBe(true)
          })
          expect(await ctx.tool.list()).toEqual(before)
          const previous = calls
          await ctx.tool.reload()
          expect(await ctx.tool.list()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.tool.reload()
          expect(await ctx.tool.list()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("vcs", async () => {
          const before = await ctx.vcs.status()
          let calls = 0
          const registration = await ctx.vcs.transform(() => {
            calls++
          })
          expect(await ctx.vcs.status()).toEqual(before)
          const previous = calls
          await ctx.vcs.reload()
          expect(await ctx.vcs.status()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.vcs.reload()
          expect(await ctx.vcs.status()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("websearch", async () => {
          const before = await ctx.websearch.providers()
          let calls = 0
          const registration = await ctx.websearch.transform(() => {
            calls++
          })
          expect(await ctx.websearch.providers()).toEqual(before)
          const previous = calls
          await ctx.websearch.reload()
          expect(await ctx.websearch.providers()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.websearch.reload()
          expect(await ctx.websearch.providers()).toEqual(before)
          expect(calls).toBe(disposed)
        })

        await attempt("experimental.artifact", async () => {
          const read = () => Effect.runPromiseWith(env)(artifacts.prompts())
          const before = await read()
          let calls = 0
          const registration = await ctx.experimental.artifact.transform(() => {
            calls++
          })
          expect(await read()).toEqual(before)
          const previous = calls
          await ctx.experimental.artifact.reload()
          expect(await read()).toEqual(before)
          expect(calls).toBeGreaterThan(previous)
          const disposed = calls
          await registration.dispose()
          await ctx.experimental.artifact.reload()
          expect(await read()).toEqual(before)
          expect(calls).toBe(disposed)
        })
      },
    }).effect(effectContext)

    expect(failures).toEqual([])
  }),
)
