import { expect, test } from "bun:test"
import { join } from "node:path"
import { OpenCode } from "@opencode/sdk"

test("instance storage persists and removes values across fresh host processes", async () => {
  const phase = Bun.env.INSTANCE_STORAGE_PHASE
  const directory = Bun.env.INSTANCE_STORAGE_ROOT
  if (phase !== "A" && phase !== "B" && phase !== "C") {
    throw new Error("INSTANCE_STORAGE_PHASE must be A, B, or C")
  }
  if (!directory) throw new Error("INSTANCE_STORAGE_ROOT must be provided")

  let storage: {
    get: (key: string) => Promise<unknown>
    set: (key: string, value: { value: string }) => Promise<void>
    remove: (key: string) => Promise<void>
  } | undefined
  const host = await OpenCode.create({
    database: { path: join(directory, "database.sqlite") },
    config: { directory, project: false, content: "{}" },
    models: { fetch: false },
    fs: { filewatcher: false },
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
    const session = await host.sessions.create({
      title: "Storage instance",
      location: { directory },
      metadata: { account: "A" },
    })
    await host.permission.list({ sessionID: session.id })
    if (!storage) throw new Error("Instance storage was not configured")

    if (phase === "A") {
      expect(await storage.get("fixture")).toBeUndefined()
      await storage.set("fixture", { value: "saved" })
      expect(await storage.get("fixture")).toEqual({ value: "saved" })
      return
    }

    if (phase === "B") {
      expect(await storage.get("fixture")).toEqual({ value: "saved" })
      await storage.remove("fixture")
      expect(await storage.get("fixture")).toBeUndefined()
      return
    }

    expect(await storage.get("fixture")).toBeUndefined()
  } finally {
    await host.close()
  }
})
