import assert from "node:assert/strict"
import net from "node:net"
import { createServer, type Server } from "node:http"

const load = (name: string) => import(Bun.resolveSync(name, process.cwd()))
const { Effect } = await load("effect")
const { FetchHttpClient, HttpClient, HttpClientRequest } = await load("effect/unstable/http")
const { Location } = await load("@opencode/schema/location")
const { Project } = await load("@opencode/schema/project")
const { Session } = await load("@opencode/schema/session")
const { Notification } = await load("@opencode/core/notification")

const marker = {
  botToken: "SYNTHETIC_BOT_TOKEN_NP",
  chatId: "SYNTHETIC_CHAT_ID_NP",
  proxyUser: "SYNTHETIC_PROXY_USER_NP",
  proxyPassword: "SYNTHETIC_PROXY_PASSWORD_NP",
  response: "SYNTHETIC_PROXY_RESPONSE_NP",
}
const envNames = ["HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "all_proxy", "ALL_PROXY", "NO_PROXY", "no_proxy"] as const
const savedEnv = new Map<(typeof envNames)[number], string | undefined>(envNames.map((name) => [name, process.env[name]]))
const report = {
  requirementIds: ["NP01", "NP02", "NP03", "NP04"],
  gates: { NP01: false, NP02: false, NP03: false, NP04: false },
  caseCounts: { direct: 0, connect: 0, noProxy: 0, matching: 0 },
  proxyObservations: [] as Array<{
    caseLabel: string
    authorities: string[]
    directRequests: number
    closedBeforeShutdown: boolean | null
    refusalAfterStop: { selected: string; alternate: string }
    redaction: boolean
  }>,
}

function restoreEnv() {
  for (const name of envNames) {
    const value = savedEnv.get(name)
    if (value === undefined) delete process.env[name]
    else process.env[name] = value
  }
}

function clearProxyEnv() {
  for (const name of envNames) delete process.env[name]
}

function endpoint(server: net.Server | Server) {
  const address = server.address()
  assert(address && typeof address !== "string")
  return `http://127.0.0.1:${address.port}`
}

async function listen(server: net.Server | Server) {
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject)
    server.listen(0, "127.0.0.1", resolve)
  })
  return endpoint(server)
}

async function close(server: net.Server | Server) {
  if (!server.listening) return
  await new Promise<void>((resolve, reject) => server.close((error) => (error ? reject(error) : resolve())))
}

async function refusal(url: string) {
  const address = new URL(url)
  return new Promise<string>((resolve) => {
    const socket = net.connect(Number(address.port), address.hostname)
    socket.once("connect", () => {
      socket.destroy()
      resolve("connected")
    })
    socket.once("error", (error: NodeJS.ErrnoException) => resolve(error.code ?? "unknown"))
  })
}

function fixtureConfig(proxy?: { mode: "direct" } | { mode: "url"; url: string } | { mode: "environment" }) {
  return {
    fixture: {
      type: "telegram" as const,
      botToken: marker.botToken,
      chatId: marker.chatId,
      ...(proxy ? { proxy } : {}),
    },
  }
}

const message = {
  kind: "attention" as const,
  subject: "permission",
  session: {
    id: Session.ID.make("ses_fixture"),
    title: "Fixture",
    projectID: Project.ID.make("prj_fixture"),
    location: Location.Ref.make({ directory: "/owned/project" }),
  },
}
const originalURL = `https://api.telegram.org/bot${marker.botToken}/sendMessage`

async function receiver() {
  const requests: Array<{ method: string | undefined; url: string | undefined }> = []
  const server = createServer((request, response) => {
    requests.push({ method: request.method, url: request.url })
    request.resume()
    request.on("end", () => {
      response.writeHead(200, { "Content-Type": "application/json", Connection: "close" })
      response.end(JSON.stringify({ ok: true }))
    })
  })
  return { server, url: await listen(server), requests }
}

async function connectProxy(caseLabel: string) {
  const authorities: string[] = []
  const sockets = new Set<net.Socket>()
  let connectionClosed = false
  const server = net.createServer((socket) => {
    sockets.add(socket)
    let data = ""
    socket.on("close", () => {
      connectionClosed = true
      sockets.delete(socket)
    })
    socket.on("data", (chunk) => {
      data += chunk.toString()
      const line = data.split("\r\n", 1)[0]
      if (!line.startsWith("CONNECT ") || authorities.length) return
      authorities.push(line.slice("CONNECT ".length).split(" ", 1)[0])
      socket.write(
        `HTTP/1.1 503 Service Unavailable\r\nContent-Length: ${marker.response.length}\r\nConnection: close\r\n\r\n${marker.response}`,
      )
    })
  })
  const url = await listen(server)
  const authenticated = new URL(url)
  authenticated.username = marker.proxyUser
  authenticated.password = marker.proxyPassword
  return {
    caseLabel,
    server,
    url: authenticated.toString(),
    plainURL: url,
    authorities,
    sockets,
    closed: () => connectionClosed,
  }
}

async function stopProxy(proxy: Awaited<ReturnType<typeof connectProxy>>) {
  for (const socket of proxy.sockets) socket.destroy()
  await close(proxy.server)
}

async function send(configured: ReturnType<typeof fixtureConfig>, ownedReceiverURL: string) {
  return Effect.runPromise(
    Effect.scoped(
      Effect.provide(
        Effect.gen(function* () {
          const actual = yield* HttpClient.HttpClient
          const mapped = actual.pipe(
            HttpClient.mapRequest((req) => {
              if (req.url !== originalURL) throw new Error("unexpected route")
              return HttpClientRequest.setUrl(req, ownedReceiverURL)
            }),
          )
          const [dest] = Notification.destinations(configured, mapped)
          return yield* dest.provider.send(message)
        }),
        FetchHttpClient.layer,
      ),
    ),
  )
}

async function sendExpectTransportFailure(configured: ReturnType<typeof fixtureConfig>, ownedReceiverURL: string) {
  return Effect.runPromise(
    Effect.scoped(
      Effect.provide(
        Effect.gen(function* () {
          const actual = yield* HttpClient.HttpClient
          const mapped = actual.pipe(
            HttpClient.mapRequest((req) => {
              if (req.url !== originalURL) throw new Error("unexpected route")
              return HttpClientRequest.setUrl(req, ownedReceiverURL)
            }),
          )
          const [dest] = Notification.destinations(configured, mapped)
          const error = yield* dest.provider.send(message).pipe(Effect.flip)
          assert(error instanceof Notification.TransportError)
          assert.equal(error.destination, "fixture")
          assert.equal(error.reason, "transport failure")
          const serialized = JSON.stringify(error)
          const redaction = [marker.botToken, marker.chatId, marker.proxyUser, marker.proxyPassword, marker.response].every(
            (secret) => !serialized.includes(secret),
          )
          assert.equal(redaction, true)
          return {
            destination: error.destination,
            reason: error.reason,
            tag: error._tag,
            redaction,
          }
        }),
        FetchHttpClient.layer,
      ),
    ),
  )
}

async function waitForClose(proxy: Awaited<ReturnType<typeof connectProxy>>) {
  for (let index = 0; index < 30 && !proxy.closed(); index++) await Bun.sleep(10)
  return proxy.closed()
}

async function directModes() {
  clearProxyEnv()
  for (const configured of [fixtureConfig(), fixtureConfig({ mode: "direct" })]) {
    const owned = await receiver()
    try {
      await send(configured, owned.url)
      assert.equal(owned.requests.length, 1)
      assert.equal(owned.requests[0].method, "POST")
      assert.equal(owned.requests[0].url?.includes(marker.botToken), false)
      report.caseCounts.direct++
    } finally {
      await close(owned.server)
    }
  }
  report.gates.NP01 = true
}

async function proxyCase(caseLabel: string, mode: "url" | "environment") {
  clearProxyEnv()
  const selected = await connectProxy(caseLabel)
  const alternate = await connectProxy(mode === "url" ? "alternate-B" : "alternate-A")
  const owned = await receiver()
  let closedBeforeShutdown = false
  let selectedRefusal = "not-stopped"
  let alternateRefusal = "not-stopped"
  try {
    if (mode === "url") {
      const configured = fixtureConfig({ mode: "url", url: selected.url })
      assert.deepEqual(await sendExpectTransportFailure(configured, owned.url), {
        destination: "fixture",
        reason: "transport failure",
        tag: "Notification.TransportError",
        redaction: true,
      })
    } else {
      process.env.HTTPS_PROXY = selected.url
      const configured = fixtureConfig({ mode: "environment" })
      assert.deepEqual(await sendExpectTransportFailure(configured, owned.url), {
        destination: "fixture",
        reason: "transport failure",
        tag: "Notification.TransportError",
        redaction: true,
      })
    }
    assert.deepEqual(selected.authorities, ["api.telegram.org:443"], selected.caseLabel)
    assert.deepEqual(alternate.authorities, [], alternate.caseLabel)
    assert.equal(owned.requests.length, 0)
    closedBeforeShutdown = await waitForClose(selected)
    assert.equal(closedBeforeShutdown, true)
    report.caseCounts.connect++
    report.proxyObservations.push({
      caseLabel: selected.caseLabel,
      authorities: [...selected.authorities],
      directRequests: owned.requests.length,
      closedBeforeShutdown,
      refusalAfterStop: { selected: "pending", alternate: "pending" },
      redaction: true,
    })
  } finally {
    await close(owned.server)
    await stopProxy(selected)
    await stopProxy(alternate)
  }

  selectedRefusal = await refusal(selected.plainURL)
  alternateRefusal = await refusal(alternate.plainURL)
  assert.equal(selectedRefusal, "ECONNREFUSED")
  assert.equal(alternateRefusal, "ECONNREFUSED")
  report.proxyObservations[report.proxyObservations.length - 1].refusalAfterStop = {
    selected: selectedRefusal,
    alternate: alternateRefusal,
  }
}

async function noProxyAndMatcher() {
  clearProxyEnv()
  const owned = await receiver()
  const selected = await connectProxy("environment-excluded")
  process.env.HTTPS_PROXY = selected.url
  process.env.NO_PROXY = "api.telegram.org"
  try {
    await send(fixtureConfig({ mode: "environment" }), owned.url)
    assert.equal(owned.requests.length, 1)
    assert.deepEqual(selected.authorities, [], selected.caseLabel)
    report.caseCounts.noProxy++

    assert.equal(Notification.environmentProxy("https://api.telegram.org/send", { HTTPS_PROXY: "upper", https_proxy: "lower" }), "lower")
    assert.equal(Notification.environmentProxy("https://api.telegram.org/send", { HTTPS_PROXY: "upper", https_proxy: "   " }), "upper")
    assert.equal(Notification.environmentProxy("https://api.telegram.org/send", { HTTPS_PROXY: "proxy", NO_PROXY: "api.telegram.org" }), undefined)
    assert.equal(Notification.environmentProxy("https://a.api.telegram.org/send", { HTTPS_PROXY: "proxy", NO_PROXY: ".api.telegram.org" }), undefined)
    assert.equal(Notification.environmentProxy("https://[2001:db8::1]:8443/send", { HTTPS_PROXY: "proxy", NO_PROXY: "[2001:db8::1]:8443" }), undefined)
    assert.equal(Notification.environmentProxy("https://api.telegram.org:8443/send", { HTTPS_PROXY: "proxy", NO_PROXY: "api.telegram.org:8443" }), undefined)
    assert.equal(Notification.environmentProxy("https://anything.example/send", { HTTPS_PROXY: "proxy", NO_PROXY: "*" }), undefined)
    report.caseCounts.matching = 7
  } finally {
    await close(owned.server)
    await stopProxy(selected)
  }
  const selectedRefusal = await refusal(selected.plainURL)
  assert.equal(selectedRefusal, "ECONNREFUSED")
  report.proxyObservations.push({
    caseLabel: selected.caseLabel,
    authorities: [...selected.authorities],
    directRequests: owned.requests.length,
    closedBeforeShutdown: null,
    refusalAfterStop: { selected: selectedRefusal, alternate: "not-created" },
    redaction: true,
  })
  report.gates.NP03 = true
  report.gates.NP04 = true
}

let failedGate = "setup"
try {
  failedGate = "NP01"
  await directModes()
  failedGate = "NP02"
  await proxyCase("explicit-url-A", "url")
  report.gates.NP02 = true
  failedGate = "NP03"
  await proxyCase("environment-B", "environment")
  report.gates.NP03 = true
  failedGate = "NP03/NP04"
  await noProxyAndMatcher()
  console.log(JSON.stringify(report))
} catch {
  console.log(JSON.stringify({ ...report, failedGate, result: "failed" }))
  process.exitCode = 1
} finally {
  restoreEnv()
}
