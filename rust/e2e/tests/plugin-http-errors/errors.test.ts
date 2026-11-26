import { expect, it } from "bun:test"
import { ClientError, isUnauthorizedError, OpenCode } from "@opencode/client"

const BASE = "http://127.0.0.1:1/owned-prefix/"
const CARDS_PATH = process.env.TC_CARDS
if (!CARDS_PATH) throw new Error("TC_CARDS must point to the validated public card manifest")

type Card = {
  sdkPath: string
  operationId: string
  input: null | Record<string, unknown>
  verb: string
  path: string
  query: [string, string][]
  bodyKind: "none" | "json" | "binary"
  body: unknown
  headers: Record<string, string>
  inputType?: string
}

type Manifest = { cases: Card[] }
type RequestOptions = { headers?: HeadersInit; signal?: AbortSignal }
type Client = ReturnType<typeof OpenCode.make>
type RequestRecord = { url?: string; init?: RequestInit; calls: number }

const manifest = (await Bun.file(CARDS_PATH).json()) as Manifest
if (manifest.cases.length !== 167) throw new Error(`Expected 167 cards, received ${manifest.cases.length}`)
if (new Set(manifest.cases.map((card) => card.sdkPath)).size !== manifest.cases.length) {
  throw new Error("Card manifest contains duplicate sdkPath values")
}

for (const card of manifest.cases) {
  it(`${card.sdkPath} unauthorized`, async () => {
    const { client, recorded } = setup(card, async () => new Response(
      JSON.stringify({ _tag: "UnauthorizedError", message: "fixture denied" }),
      { status: 401, headers: { "content-type": "application/json" } },
    ))
    let failure: unknown
    try {
      await invoke(client, card)
    } catch (error) {
      failure = error
    }
    expect(isUnauthorizedError(failure)).toBe(true)
    if (isUnauthorizedError(failure)) {
      expect(failure._tag).toBe("UnauthorizedError")
      expect(failure.message).toBe("fixture denied")
    }
    verifyRequest(card, recorded)
  })

  it(`${card.sdkPath} unexpected`, async () => {
    const { client, recorded } = setup(card, async () => new Response("unexpected", { status: 599 }))
    let failure: unknown
    try {
      await invoke(client, card)
    } catch (error) {
      failure = error
    }
    expect(failure).toBeInstanceOf(ClientError)
    if (failure instanceof ClientError) expect(failure.reason).toBe("UnexpectedStatus")
    verifyRequest(card, recorded)
  })

  it(`${card.sdkPath} transport`, async () => {
    const { client, recorded } = setup(card, async () => { throw new Error("fixture transport") })
    let failure: unknown
    try {
      await invoke(client, card)
    } catch (error) {
      failure = error
    }
    expect(failure).toBeInstanceOf(ClientError)
    if (failure instanceof ClientError) expect(failure.reason).toBe("Transport")
    verifyRequest(card, recorded)
  })
}

function setup(card: Card, respond: typeof fetch): { client: Client; recorded: RequestRecord } {
  const recorded: RequestRecord = { calls: 0 }
  return {
    client: OpenCode.make({
      baseUrl: BASE,
      headers: { "x-fixture": "base" },
      fetch: async (input, init) => {
        recorded.calls += 1
        recorded.url = input.toString()
        recorded.init = init
        return respond(input, init)
      },
    }),
    recorded,
  }
}

async function invoke(client: Client, card: Card) {
  const segments = card.sdkPath.split(".")
  const methodName = segments.pop()
  if (!methodName) throw new Error(`Invalid sdkPath: ${card.sdkPath}`)
  const owner = segments.reduce<unknown>((value, segment) => {
    if (value === null || (typeof value !== "object" && typeof value !== "function") || !(segment in value)) {
      throw new Error(`Cannot resolve public SDK path: ${card.sdkPath}`)
    }
    return (value as Record<string, unknown>)[segment]
  }, client)
  if (owner === null || (typeof owner !== "object" && typeof owner !== "function") || !(methodName in owner)) {
    throw new Error(`Cannot resolve public SDK method: ${card.sdkPath}`)
  }
  const method = (owner as Record<string, unknown>)[methodName]
  if (typeof method !== "function") throw new Error(`SDK path is not callable: ${card.sdkPath}`)

  const options: RequestOptions = {}
  if (card.input === null) return method.call(owner, options)
  const input = { ...card.input }
  if (card.bodyKind === "binary") {
    if (!Array.isArray(card.body)) throw new Error(`Invalid binary card: ${card.sdkPath}`)
    input.payload = Uint8Array.from(card.body)
  }
  return method.call(owner, input, options)
}

function verifyRequest(card: Card, recorded: RequestRecord) {
  expect(recorded.calls).toBe(1)
  expect(recorded.url).toBeDefined()
  const actualUrl = new URL(recorded.url!)
  const expectedUrl = new URL(card.path.slice(1), BASE)
  expect(actualUrl.origin).toBe(new URL(BASE).origin)
  expect(actualUrl.pathname).toBe(expectedUrl.pathname)
  expect([...actualUrl.searchParams]).toEqual(card.query)
  expect(recorded.init?.method).toBe(card.verb)

  const actualHeaders = new Headers(recorded.init?.headers)
  const expectedHeaders = new Headers({ "x-fixture": "base", ...card.headers })
  expect([...actualHeaders.entries()].sort()).toEqual([...expectedHeaders.entries()].sort())

  if (card.bodyKind === "none") {
    expect(recorded.init?.body).toBeUndefined()
    return
  }
  if (card.bodyKind === "json") {
    const actualBody = recorded.init?.body
    expect(typeof actualBody).toBe("string")
    if (typeof actualBody !== "string") throw new Error(`Expected JSON request body for ${card.sdkPath}`)
    expect(JSON.parse(actualBody)).toEqual(card.body)
    return
  }
  if (!Array.isArray(card.body)) throw new Error(`Invalid binary body: ${card.sdkPath}`)
  const actualBody = recorded.init?.body
  if (actualBody instanceof Uint8Array) {
    expect([...actualBody]).toEqual(card.body)
    return
  }
  if (actualBody instanceof ArrayBuffer) {
    expect([...new Uint8Array(actualBody)]).toEqual(card.body)
    return
  }
  throw new Error(`Unexpected binary request body for ${card.sdkPath}`)
}
