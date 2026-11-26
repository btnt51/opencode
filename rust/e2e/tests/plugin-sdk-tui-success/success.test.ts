import { expect, test } from "bun:test"
import { fileURLToPath } from "node:url"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"

test("a loaded file plugin streams session log events and calls typed RPC", async () => {
  const logRequests: { method: string; pathname: string; after: string | null }[] = []
  const rpcRequests: { method: string; pathname: string; body: unknown }[] = []
  const pluginDirectory = fileURLToPath(new URL("./plugin/", import.meta.url))
  const selected = {
    id: "evt_model",
    created: 1717171717000,
    type: "session.model.selected",
    durable: { aggregateID: "ses_sdk", seq: 6, version: 1 },
    data: { sessionID: "ses_sdk", model: { id: "claude", providerID: "anthropic" } },
  }
  const synced = { type: "log.synced", aggregateID: "ses_sdk", seq: 6 }

  await using app = await createAppFixture({
    config: { animations: false, plugins: [pluginDirectory] },
    fetch: async (_url, request) => {
      const url = new URL(request.url)
      if (request.method === "GET" && url.pathname === "/api/experimental/session/ses_sdk/log") {
        logRequests.push({ method: request.method, pathname: url.pathname, after: url.searchParams.get("after") })
        return new Response(
          [selected, synced].map((event) => `data: ${JSON.stringify(event)}\n\n`).join(""),
          { headers: { "content-type": "text/event-stream" } },
        )
      }
      if (request.method === "POST" && url.pathname === "/api/rpc/fixture.tui-sdk/echo") {
        const body = await request.json()
        rpcRequests.push({ method: request.method, pathname: url.pathname, body })
        return Response.json({ output: { text: "echo:owned" } })
      }
    },
  })

  await app.ready
  await app.waitForFrame((frame: string) => frame.includes("SDK log 6 synced 6 RPC echo:owned"))

  expect(logRequests).toHaveLength(1)
  expect(logRequests[0].method).toBe("GET")
  expect(logRequests[0].pathname).toBe("/api/experimental/session/ses_sdk/log")
  expect(logRequests[0].after).toBe("5")

  expect(rpcRequests).toHaveLength(1)
  expect(rpcRequests[0].method).toBe("POST")
  expect(rpcRequests[0].pathname).toBe("/api/rpc/fixture.tui-sdk/echo")
  expect(rpcRequests[0].body).toEqual({ input: { text: "owned" } })
})
