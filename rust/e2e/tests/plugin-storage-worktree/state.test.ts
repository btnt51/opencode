import { expect } from "bun:test"
import { Database } from "@opencode/core/database/database"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Project } from "@opencode/core/project"
import { ProjectTable } from "@opencode/core/project/sql"
import { AbsolutePath } from "@opencode/core/schema"
import { Worktree } from "@opencode/core/worktree"
import { WorktreeTable } from "@opencode/core/worktree/sql"
import { Effect } from "effect"
import fs from "fs/promises"
import path from "path"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const it = testEffect(PluginTestLayer)

it.live("Effect plugin storage and local worktree operations have real readbacks", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const pluginID = `rust-storage-worktree-effect-${crypto.randomUUID()}`
    const context = yield* PluginHost.make(plugins, pluginID)
    const sameID = yield* PluginHost.make(plugins, pluginID)
    const otherID = yield* PluginHost.make(plugins, `rust-storage-worktree-effect-other-${crypto.randomUUID()}`)

    expect(yield* context.storage.get("scope:a")).toBeUndefined()
    yield* context.storage.set("scope:a", { value: "a" })
    yield* context.storage.set("scope:b", { value: "b" })
    yield* context.storage.set("scope:c", { value: "c" })
    yield* context.storage.set("other:x", { value: "x" })
    yield* context.storage.set("scope:b", { value: "overwritten" })
    expect(yield* context.storage.scan({ prefix: "scope:", limit: 2 })).toEqual({
      entries: [
        { key: "scope:a", value: { value: "a" } },
        { key: "scope:b", value: { value: "overwritten" } },
      ],
      next: "scope:b",
    })
    const page = yield* context.storage.scan({ prefix: "scope:", after: "scope:b", limit: 2 })
    expect(page.entries).toEqual([{ key: "scope:c", value: { value: "c" } }])
    expect(page.next).toBeUndefined()
    expect(yield* sameID.storage.get("scope:a")).toEqual({ value: "a" })
    expect(yield* otherID.storage.scan({ prefix: "" })).toEqual({ entries: [] })
    yield* sameID.storage.remove("scope:a")
    yield* sameID.storage.remove("scope:b")
    yield* sameID.storage.remove("scope:c")
    yield* sameID.storage.remove("other:x")
    expect(yield* context.storage.scan({ prefix: "" })).toEqual({ entries: [] })

    const { db } = yield* Database.Service
    const projectID = Project.ID.make(`rust-plugin-effect-${crypto.randomUUID()}`)
    const sourceDirectory = AbsolutePath.make(context.location.directory)
    yield* db
      .insert(ProjectTable)
      .values({ id: projectID, worktree: sourceDirectory, sandboxes: [], time_created: Date.now(), time_updated: Date.now() })
      .run()
      .pipe(Effect.orDie)
    yield* db
      .insert(WorktreeTable)
      .values({ project_id: projectID, directory: sourceDirectory })
      .run()
      .pipe(Effect.orDie)

    const parent = path.join(sourceDirectory, `.plugin-worktree-${crypto.randomUUID()}`)
    const createdDirectory = path.join(parent, "created")
    const discoveredDirectory = path.join(parent, "discovered")
    const strategyID = "plugin-storage-worktree-effect"
    yield* context.worktree.transform((editor) =>
      editor.add({
        id: Worktree.StrategyID.make(`${strategyID}-first`),
        create: (input) =>
          Effect.promise(async () => {
            await fs.mkdir(input.directory, { recursive: true })
            await fs.writeFile(path.join(input.directory, "owned-marker"), "first")
            return { directory: input.directory, type: "worktree" as const }
          }),
        list: () => Effect.succeed([]),
        remove: () => Effect.void,
      }),
    )
    yield* context.worktree.transform((editor) =>
      editor.add({
        id: Worktree.StrategyID.make(strategyID),
        create: (input) =>
          Effect.promise(async () => {
            await fs.mkdir(input.directory, { recursive: true })
            await fs.writeFile(path.join(input.directory, "owned-marker"), "created")
            return { directory: input.directory, type: "worktree" as const }
          }),
        list: () =>
          Effect.promise(async () =>
            (await fs.stat(discoveredDirectory).then(() => true, () => false))
              ? [{ directory: AbsolutePath.make(discoveredDirectory), type: "worktree" as const }]
              : [],
          ),
        remove: (input) => Effect.promise(() => fs.rm(input.directory, { recursive: true })),
      }),
    )
    yield* context.worktree.reload()
    const created = yield* context.worktree.create({ projectID, name: "created", directory: parent })
    expect(created.directory).toBe(AbsolutePath.make(createdDirectory))
    expect(yield* Effect.promise(() => Bun.file(path.join(createdDirectory, "owned-marker")).text())).toBe("created")
    expect(yield* context.worktree.list({ projectID })).toContainEqual({
      directory: AbsolutePath.make(createdDirectory),
      strategy: strategyID,
    })

    yield* Effect.promise(async () => {
      await fs.mkdir(discoveredDirectory, { recursive: true })
      await fs.writeFile(path.join(discoveredDirectory, "owned-marker"), "discovered")
    })
    expect(yield* context.worktree.list({ projectID })).not.toContainEqual({
      directory: AbsolutePath.make(discoveredDirectory),
      strategy: strategyID,
    })
    yield* context.worktree.refresh({ projectID })
    expect(yield* context.worktree.list({ projectID })).toContainEqual({
      directory: AbsolutePath.make(discoveredDirectory),
      strategy: strategyID,
    })
    expect(yield* Effect.promise(() => Bun.file(path.join(discoveredDirectory, "owned-marker")).text())).toBe("discovered")
    yield* Effect.promise(() => fs.rm(discoveredDirectory, { recursive: true }))
    yield* context.worktree.refresh({ projectID })
    expect(yield* context.worktree.list({ projectID })).not.toContainEqual({
      directory: AbsolutePath.make(discoveredDirectory),
      strategy: strategyID,
    })

    yield* context.worktree.remove({ projectID, directory: AbsolutePath.make(createdDirectory), force: false })
    expect(
      yield* Effect.promise(() =>
        fs.stat(createdDirectory).then(
          () => false,
          (error) => {
            expect(error).toMatchObject({ code: "ENOENT" })
            return true
          },
        ),
      ),
    ).toBe(true)
    expect(yield* context.worktree.list({ projectID })).not.toContainEqual({
      directory: AbsolutePath.make(createdDirectory),
      strategy: strategyID,
    })
    expect(yield* Effect.promise(() => fs.stat(sourceDirectory).then((item) => item.isDirectory()))).toBe(true)
    yield* Effect.promise(() => fs.rm(parent, { recursive: true, force: true }))
  }),
)

it.live("Promise plugin storage and local worktree operations have real readbacks", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const pluginID = `rust-storage-worktree-promise-${crypto.randomUUID()}`
    const context = yield* PluginHost.make(plugins, pluginID)
    const sameID = yield* PluginHost.make(plugins, pluginID)
    const otherID = yield* PluginHost.make(plugins, `rust-storage-worktree-promise-other-${crypto.randomUUID()}`)
    const { db } = yield* Database.Service
    const projectID = Project.ID.make(`rust-plugin-promise-${crypto.randomUUID()}`)
    const sourceDirectory = AbsolutePath.make(context.location.directory)
    yield* db
      .insert(ProjectTable)
      .values({ id: projectID, worktree: sourceDirectory, sandboxes: [], time_created: Date.now(), time_updated: Date.now() })
      .run()
      .pipe(Effect.orDie)
    yield* db
      .insert(WorktreeTable)
      .values({ project_id: projectID, directory: sourceDirectory })
      .run()
      .pipe(Effect.orDie)

    const parent = path.join(sourceDirectory, `.plugin-worktree-${crypto.randomUUID()}`)
    const createdDirectory = path.join(parent, "created")
    const discoveredDirectory = path.join(parent, "discovered")
    const strategyID = "plugin-storage-worktree-promise"
    yield* PluginPromise.fromPromise({
      id: pluginID,
      async setup(ctx) {
        expect(await ctx.storage.get("scope:a")).toBeUndefined()
        await ctx.storage.set("scope:a", { value: "a" })
        await ctx.storage.set("scope:b", { value: "b" })
        await ctx.storage.set("scope:c", { value: "c" })
        await ctx.storage.set("other:x", { value: "x" })
        await ctx.storage.set("scope:b", { value: "overwritten" })
        expect(await ctx.storage.scan({ prefix: "scope:", limit: 2 })).toEqual({
          entries: [
            { key: "scope:a", value: { value: "a" } },
            { key: "scope:b", value: { value: "overwritten" } },
          ],
          next: "scope:b",
        })
        const page = await ctx.storage.scan({ prefix: "scope:", after: "scope:b", limit: 2 })
        expect(page.entries).toEqual([{ key: "scope:c", value: { value: "c" } }])
        expect(page.next).toBeUndefined()

        await ctx.worktree.transform((editor) =>
          editor.add({
            id: Worktree.StrategyID.make(`${strategyID}-first`),
            create: async (input, { signal }) => {
              expect(signal.aborted).toBe(false)
              await fs.mkdir(input.directory, { recursive: true })
              await fs.writeFile(path.join(input.directory, "owned-marker"), "first")
              return { directory: input.directory, type: "worktree" as const }
            },
            list: async (_sourceDirectory, { signal }) => {
              expect(signal.aborted).toBe(false)
              return []
            },
            remove: async (_input, { signal }) => {
              expect(signal.aborted).toBe(false)
            },
          }),
        )
        await ctx.worktree.transform((editor) =>
          editor.add({
            id: Worktree.StrategyID.make(strategyID),
            create: async (input, { signal }) => {
              expect(signal.aborted).toBe(false)
              await fs.mkdir(input.directory, { recursive: true })
              await fs.writeFile(path.join(input.directory, "owned-marker"), "created")
              return { directory: input.directory, type: "worktree" as const }
            },
            list: async (_sourceDirectory, { signal }) => {
              expect(signal.aborted).toBe(false)
              const exists = await fs.stat(discoveredDirectory).then(() => true, () => false)
              return exists ? [{ directory: AbsolutePath.make(discoveredDirectory), type: "worktree" as const }] : []
            },
            remove: async (input, { signal }) => {
              expect(signal.aborted).toBe(false)
              await fs.rm(input.directory, { recursive: true })
            },
          }),
        )
        await ctx.worktree.reload()
        const created = await ctx.worktree.create({ projectID, name: "created", directory: parent })
        expect(created.directory).toBe(AbsolutePath.make(createdDirectory))
        expect(await Bun.file(path.join(createdDirectory, "owned-marker")).text()).toBe("created")
        expect(await ctx.worktree.list({ projectID })).toContainEqual({
          directory: AbsolutePath.make(createdDirectory),
          strategy: strategyID,
        })

        await fs.mkdir(discoveredDirectory, { recursive: true })
        await fs.writeFile(path.join(discoveredDirectory, "owned-marker"), "discovered")
        expect(await ctx.worktree.list({ projectID })).not.toContainEqual({
          directory: AbsolutePath.make(discoveredDirectory),
          strategy: strategyID,
        })
        await ctx.worktree.refresh({ projectID })
        expect(await ctx.worktree.list({ projectID })).toContainEqual({
          directory: AbsolutePath.make(discoveredDirectory),
          strategy: strategyID,
        })
        expect(await Bun.file(path.join(discoveredDirectory, "owned-marker")).text()).toBe("discovered")
        await fs.rm(discoveredDirectory, { recursive: true })
        await ctx.worktree.refresh({ projectID })
        expect(await ctx.worktree.list({ projectID })).not.toContainEqual({
          directory: AbsolutePath.make(discoveredDirectory),
          strategy: strategyID,
        })

        await ctx.worktree.remove({ projectID, directory: AbsolutePath.make(createdDirectory), force: false })
        await expect(fs.stat(createdDirectory)).rejects.toMatchObject({ code: "ENOENT" })
        expect(await ctx.worktree.list({ projectID })).not.toContainEqual({
          directory: AbsolutePath.make(createdDirectory),
          strategy: strategyID,
        })
        expect((await fs.stat(sourceDirectory)).isDirectory()).toBe(true)

      },
    }).effect(context)
    expect(yield* sameID.storage.get("scope:a")).toEqual({ value: "a" })
    expect(yield* otherID.storage.scan({ prefix: "" })).toEqual({ entries: [] })
    yield* PluginPromise.fromPromise({
      id: pluginID,
      async setup(ctx) {
        await ctx.storage.remove("scope:a")
        await ctx.storage.remove("scope:b")
        await ctx.storage.remove("scope:c")
        await ctx.storage.remove("other:x")
        expect(await ctx.storage.scan({ prefix: "" })).toEqual({ entries: [] })
      },
    }).effect(context)
    yield* Effect.promise(() => fs.rm(parent, { recursive: true, force: true }))
  }),
)
