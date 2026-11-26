import { describe, expect, test } from "bun:test"
import { mkdtemp, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { OpenCode } from "@opencode/sdk"
import { Rpc } from "@opencode/plugin/rpc"

const definition = Rpc.define({
  id: "fixture.instances.lifecycle",
  methods: {
    echo: {
      input: { type: "string" },
      output: { type: "string" },
    },
  },
  events: {},
})

const config = (directory: string) => ({
  database: { path: join(directory, "database.sqlite") },
  config: { directory, project: false, content: "{}" },
  models: { fetch: false },
  fs: { filewatcher: false },
})

describe("embedded instance lifecycle", () => {
  test("RPC registrations are isolated and become unavailable when disposed", async () => {
    const directoryA = await mkdtemp(join(tmpdir(), "opencode-instance-a-"))
    const directoryB = await mkdtemp(join(tmpdir(), "opencode-instance-b-"))
    let hostA: Awaited<ReturnType<typeof OpenCode.create>> | undefined
    let hostB: Awaited<ReturnType<typeof OpenCode.create>> | undefined
    let clientA: { echo: (value: string) => Promise<string> } | undefined
    let clientB: { echo: (value: string) => Promise<string> } | undefined
    let registrationA: { dispose: () => Promise<void> } | undefined
    let registrationB: { dispose: () => Promise<void> } | undefined

    try {
      hostA = await OpenCode.create({
        ...config(directoryA),
        instances: {
          key: (session) => String(session.metadata?.account),
          configure: () => ({
            plugins: [
              {
                id: "instance-rpc-lifecycle",
                setup: async (ctx) => {
                  registrationA = await ctx.rpc.register(definition, {
                    echo: async (value) => `A:${value}`,
                  })
                  clientA = ctx.rpc(definition)
                },
              },
            ],
          }),
        },
      })
      hostB = await OpenCode.create({
        ...config(directoryB),
        instances: {
          key: (session) => String(session.metadata?.account),
          configure: () => ({
            plugins: [
              {
                id: "instance-rpc-lifecycle",
                setup: async (ctx) => {
                  registrationB = await ctx.rpc.register(definition, {
                    echo: async (value) => `B:${value}`,
                  })
                  clientB = ctx.rpc(definition)
                },
              },
            ],
          }),
        },
      })

      const sessionA = await hostA.sessions.create({
        title: "Instance A",
        location: { directory: directoryA },
        metadata: { account: "A" },
      })
      const sessionB = await hostB.sessions.create({
        title: "Instance B",
        location: { directory: directoryB },
        metadata: { account: "B" },
      })
      await hostA.permission.list({ sessionID: sessionA.id })
      await hostB.permission.list({ sessionID: sessionB.id })

      if (!clientA || !clientB || !registrationA || !registrationB) {
        throw new Error("Both embedded instances must register their RPC")
      }
      expect(await clientA.echo("hi")).toBe("A:hi")
      expect(await clientB.echo("hi")).toBe("B:hi")

      await registrationA.dispose()
      await expect(clientA.echo("hi")).rejects.toMatchObject({ type: "rpc.unavailable" })
      expect(await clientB.echo("hi")).toBe("B:hi")

      await registrationB.dispose()
      await expect(clientB.echo("hi")).rejects.toMatchObject({ type: "rpc.unavailable" })
    } finally {
      try {
        if (hostA) await hostA.close()
      } finally {
        try {
          if (hostB) await hostB.close()
        } finally {
          await Promise.all([
            rm(directoryA, { recursive: true, force: true }),
            rm(directoryB, { recursive: true, force: true }),
          ])
        }
      }
    }
  })

  test("instance storage persists across hosts and supports removal", async () => {
    const directory = await mkdtemp(join(tmpdir(), "opencode-instance-storage-"))

    let storage: {
      get: (key: string) => Promise<unknown>
      set: (key: string, value: { value: string }) => Promise<void>
      remove: (key: string) => Promise<void>
    } | undefined

    try {
      const firstHost = await OpenCode.create({
        ...config(directory),
        instances: {
          key: (session) => String(session.metadata?.account),
          configure: () => ({
            plugins: [
              {
                id: "instance-storage-lifecycle",
                setup: async (ctx) => {
                  storage = ctx.storage
                },
              },
            ],
          }),
        },
      })
      try {
        const session = await firstHost.sessions.create({
          title: "Storage instance",
          location: { directory },
          metadata: { account: "A" },
        })
        await firstHost.permission.list({ sessionID: session.id })
        if (!storage) throw new Error("Instance storage was not configured")
        expect(await storage.get("fixture")).toBeUndefined()
        await storage.set("fixture", { value: "saved" })
      } finally {
        await firstHost.close()
      }

      const secondHost = await OpenCode.create({
        ...config(directory),
        instances: {
          key: (session) => String(session.metadata?.account),
          configure: () => ({
            plugins: [
              {
                id: "instance-storage-lifecycle",
                setup: async (ctx) => {
                  storage = ctx.storage
                },
              },
            ],
          }),
        },
      })

      try {
        const session = await secondHost.sessions.create({
          title: "Storage instance",
          location: { directory },
          metadata: { account: "A" },
        })
        await secondHost.permission.list({ sessionID: session.id })
        if (!storage) throw new Error("Instance storage was not configured")
        expect(await storage.get("fixture")).toEqual({ value: "saved" })
        await storage.remove("fixture")
      } finally {
        await secondHost.close()
      }

      const thirdHost = await OpenCode.create({
        ...config(directory),
        instances: {
          key: (session) => String(session.metadata?.account),
          configure: () => ({
            plugins: [
              {
                id: "instance-storage-lifecycle",
                setup: async (ctx) => {
                  storage = ctx.storage
                },
              },
            ],
          }),
        },
      })

      try {
        const session = await thirdHost.sessions.create({
          title: "Storage instance",
          location: { directory },
          metadata: { account: "A" },
        })
        await thirdHost.permission.list({ sessionID: session.id })
        if (!storage) throw new Error("Instance storage was not configured")
        expect(await storage.get("fixture")).toBeUndefined()
      } finally {
        await thirdHost.close()
      }
    } finally {
      await rm(directory, { recursive: true, force: true })
    }
  })
})
