import { describe, expect, test } from "bun:test"
import { mkdtemp, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { OpenCode } from "@opencode/sdk"
import { Rpc } from "@opencode/plugin/rpc"

const definition = Rpc.define({
  id: "fixture.instances",
  methods: {
    roundtrip: {
      input: { type: "string" },
      output: { type: "string" },
    },
  },
  events: {},
})

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((done) => {
    resolve = done
  })
  return { promise, resolve }
}

describe("embedded instance RPC reentrancy", () => {
  test("a plugin RPC handler can make a nested SDK call while its outer call is pending", async () => {
    const directory = await mkdtemp(join(tmpdir(), "opencode-instance-rpc-"))
    const handlerEntered = deferred<void>()
    const continueHandler = deferred<void>()
    let rpcClient: { roundtrip: (value: string) => Promise<string> } | undefined
    let host: Awaited<ReturnType<typeof OpenCode.create>> | undefined
    let sessionID = ""

    try {
      host = await OpenCode.create({
        database: { path: join(directory, "database.sqlite") },
        config: { directory, project: false, content: "{}" },
        models: { fetch: false },
        fs: { filewatcher: false },
        instances: {
          key: (session) => String(session.metadata?.account),
          configure: () => ({
            plugins: [
              {
                id: "instance-rpc",
                setup: async (ctx) => {
                  await ctx.rpc.register(definition, {
                    roundtrip: async (value) => {
                      handlerEntered.resolve()
                      await continueHandler.promise
                      const session = await host!.sessions.get({ sessionID })
                      return `${value}:${session.title}`
                    },
                  })
                  rpcClient = ctx.rpc(definition)
                },
              },
            ],
          }),
        },
      })

      const session = await host.sessions.create({
        title: "Instance fixture",
        location: { directory },
        metadata: { account: "A" },
      })
      sessionID = session.id
      await host.permission.list({ sessionID: session.id })

      if (!rpcClient) throw new Error("Instance RPC client was not configured")
      const outerCall = rpcClient.roundtrip("hi")
      await Promise.race([
        handlerEntered.promise,
        Bun.sleep(5_000).then(() => {
          throw new Error("RPC handler did not start before the deadline")
        }),
      ])

      let completed = false
      void outerCall.then(() => {
        completed = true
      })
      await Bun.sleep(25)
      expect(completed).toBe(false)

      continueHandler.resolve()
      const result = await Promise.race([
        outerCall,
        Bun.sleep(5_000).then(() => {
          throw new Error("Nested SDK call did not complete before the deadline")
        }),
      ])
      expect(result).toBe("hi:Instance fixture")
    } finally {
      continueHandler.resolve()
      try {
        if (host) await host.close()
      } finally {
        await rm(directory, { recursive: true, force: true })
      }
    }
  })
})
