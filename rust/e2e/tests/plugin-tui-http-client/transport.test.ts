import { expect, it } from "bun:test"
import { ClientError, isUnauthorizedError, OpenCode } from "@opencode/client"

const C = "cred fixture/a"
const S = "ses_tc/a"
const M = "msg_tc/a"
const P = "pty_tc/a"
const R = "saved fixture/a"
const J = "project fixture/a"
const BASE = "http://127.0.0.1:1/owned-prefix/"

type Client = ReturnType<typeof OpenCode.make>
type RequestOptions = { headers?: HeadersInit; signal?: AbortSignal }

type Card = {
  operationId: string
  method: string
  path: string
  body?: unknown
  successStatus: number
  successBody?: unknown
  invoke: (client: Client, options: RequestOptions) => Promise<unknown>
}

const cards: Card[] = [
  {
    operationId: "credential.activate",
    method: "POST",
    path: `/api/credential/${encodeURIComponent(C)}/activate`,
    successStatus: 204,
    invoke: (client, options) => client.credential.activate({ credentialID: C }, options),
  },
  {
    operationId: "credential.remove",
    method: "DELETE",
    path: `/api/credential/${encodeURIComponent(C)}`,
    successStatus: 204,
    invoke: (client, options) => client.credential.remove({ credentialID: C }, options),
  },
  {
    operationId: "credential.update",
    method: "PATCH",
    path: `/api/credential/${encodeURIComponent(C)}`,
    body: { label: "Fixture" },
    successStatus: 204,
    invoke: (client, options) => client.credential.update({ credentialID: C, label: "Fixture" }, options),
  },
  {
    operationId: "debug.location.list",
    method: "GET",
    path: "/api/debug/location",
    successStatus: 200,
    successBody: [],
    invoke: (client, options) => client.debug.location.list(options),
  },
  {
    operationId: "experimental.persistentPty.handoff",
    method: "POST",
    path: "/api/experimental/persistent-pty/handoff",
    successStatus: 200,
    successBody: { handoff: null },
    invoke: (client, options) => client.experimental.persistentPty.handoff(options),
  },
  {
    operationId: "experimental.persistentPty.remove",
    method: "DELETE",
    path: `/api/experimental/persistent-pty/${encodeURIComponent(P)}`,
    successStatus: 204,
    invoke: (client, options) => client.experimental.persistentPty.remove({ ptyID: P }, options),
  },
  {
    operationId: "experimental.persistentPty.shutdown",
    method: "POST",
    path: "/api/experimental/persistent-pty/shutdown",
    successStatus: 204,
    invoke: (client, options) => client.experimental.persistentPty.shutdown(options),
  },
  {
    operationId: "location.reload",
    method: "POST",
    path: "/api/location/reload",
    successStatus: 204,
    invoke: (client, options) => client.location.reload(options),
  },
  {
    operationId: "permission.saved.remove",
    method: "DELETE",
    path: `/api/permission/saved/${encodeURIComponent(R)}`,
    successStatus: 204,
    invoke: (client, options) => client.permission.saved.remove({ id: R }, options),
  },
  {
    operationId: "session.environment",
    method: "PUT",
    path: `/api/session/${encodeURIComponent(S)}/environment`,
    body: { variables: { TC: "value" } },
    successStatus: 204,
    invoke: (client, options) => client.session.environment({ sessionID: S, variables: { TC: "value" } }, options),
  },
  {
    operationId: "session.inbox.cancel",
    method: "DELETE",
    path: `/api/session/${encodeURIComponent(S)}/inbox/${encodeURIComponent(M)}`,
    successStatus: 204,
    invoke: (client, options) => client.session.inbox.cancel({ sessionID: S, inboxID: M }, options),
  },
  {
    operationId: "session.inbox.update",
    method: "PATCH",
    path: `/api/session/${encodeURIComponent(S)}/inbox/${encodeURIComponent(M)}`,
    body: { delivery: "queue" },
    successStatus: 204,
    invoke: (client, options) => client.session.inbox.update({ sessionID: S, inboxID: M, delivery: "queue" }, options),
  },
  {
    operationId: "session.remove",
    method: "DELETE",
    path: `/api/session/${encodeURIComponent(S)}`,
    successStatus: 204,
    invoke: (client, options) => client.session.remove({ sessionID: S }, options),
  },
  {
    operationId: "session.view",
    method: "POST",
    path: `/api/session/${encodeURIComponent(S)}/view`,
    body: { idle: 1 },
    successStatus: 204,
    invoke: (client, options) => client.session.view({ sessionID: S, idle: 1 }, options),
  },
  {
    operationId: "worktree.list",
    method: "GET",
    path: `/api/worktree?projectID=${encodeURIComponent(J)}`,
    successStatus: 200,
    successBody: [],
    invoke: (client, options) => client.worktree.list({ projectID: J }, options),
  },
]

for (const card of cards) {
  it(`${card.operationId} success`, async () => {
    const recorded: { url?: string; init?: RequestInit } = {}
    const signal = new AbortController().signal
    const client = OpenCode.make({
      baseUrl: BASE,
      headers: { "x-fixture": "base" },
      fetch: async (input, init) => {
        recorded.url = input.toString()
        recorded.init = init
        return new Response(card.successBody === undefined ? null : JSON.stringify(card.successBody), {
          status: card.successStatus,
          headers: card.successBody === undefined ? undefined : { "content-type": "application/json" },
        })
      },
    })

    const result = await card.invoke(client, { headers: { "x-fixture": "override" }, signal })

    const actualUrl = new URL(recorded.url!)
    const expectedUrl = new URL(card.path.slice(1), BASE)
    expect(actualUrl.pathname).toBe(expectedUrl.pathname)
    expect([...actualUrl.searchParams]).toEqual([...expectedUrl.searchParams])
    expect(recorded.init?.method).toBe(card.method)
    expect(recorded.init?.signal).toBe(signal)
    expect(new Headers(recorded.init?.headers).get("x-fixture")).toBe("override")
    if (card.body === undefined) {
      expect(recorded.init?.body).toBeUndefined()
      expect(new Headers(recorded.init?.headers).has("content-type")).toBe(false)
    } else {
      expect(recorded.init?.body).toBe(JSON.stringify(card.body))
      expect(new Headers(recorded.init?.headers).get("content-type")).toContain("application/json")
    }
    expect(result).toEqual(card.successBody)
  })

  it(`${card.operationId} unauthorized`, async () => {
    const client = OpenCode.make({
      baseUrl: BASE,
      fetch: async () => new Response(JSON.stringify({ _tag: "UnauthorizedError", message: "fixture denied" }), {
        status: 401,
        headers: { "content-type": "application/json" },
      }),
    })
    let failure: unknown
    try {
      await card.invoke(client, {})
    } catch (error) {
      failure = error
    }
    expect(isUnauthorizedError(failure)).toBe(true)
    if (isUnauthorizedError(failure)) {
      expect(failure._tag).toBe("UnauthorizedError")
      expect(failure.message).toBe("fixture denied")
    }
  })

  it(`${card.operationId} unexpected`, async () => {
    const client = OpenCode.make({ baseUrl: BASE, fetch: async () => new Response("unexpected", { status: 599 }) })
    let failure: unknown
    try {
      await card.invoke(client, {})
    } catch (error) {
      failure = error
    }
    expect(failure).toBeInstanceOf(ClientError)
    expect((failure as ClientError).reason).toBe("UnexpectedStatus")
  })

  it(`${card.operationId} transport`, async () => {
    const client = OpenCode.make({ baseUrl: BASE, fetch: async () => { throw new Error("fixture transport") } })
    let failure: unknown
    try {
      await card.invoke(client, {})
    } catch (error) {
      failure = error
    }
    expect(failure).toBeInstanceOf(ClientError)
    expect((failure as ClientError).reason).toBe("Transport")
  })
}
