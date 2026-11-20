import assert from "node:assert/strict"
import { createConnection } from "node:net"

const resolve = (specifier: string) => import(Bun.resolveSync(specifier, process.cwd()))
const [effectModule, notificationModule, sessionModule, projectModule, locationModule, httpModule] = await Promise.all([
  resolve("effect"),
  resolve("@opencode/core/notification"),
  resolve("@opencode/schema/session"),
  resolve("@opencode/schema/project"),
  resolve("@opencode/schema/location"),
  resolve("effect/unstable/http"),
])
const Effect = effectModule.Effect
const Notification = notificationModule.Notification
const Session = sessionModule.Session
const Project = projectModule.Project
const Location = locationModule.Location
const HttpClient = httpModule.HttpClient
const HttpClientRequest = httpModule.HttpClientRequest
const FetchHttpClient = httpModule.FetchHttpClient

const token = "synthetic-sensitive-token"
const chatId = "synthetic-sensitive-chat"
const description = "SYNTHETIC_SENSITIVE"
const originalURL = `https://api.telegram.org/bot${token}/sendMessage`
const session = {
  id: Session.ID.make("ses_fixture"),
  title: "Fixture",
  projectID: Project.ID.make("prj_fixture"),
  location: Location.Ref.make({ directory: "/owned/project" }),
}
const configured = {
  personal: { type: "telegram", botToken: token, chatId },
}
const message = {
  kind: "attention",
  subject: "permission",
  session,
}
const results = []
const safeReasons = ["HTTP 401", "Telegram rejected request", "transport failure", "HTTP 429", "timeout"]

function connectionResult(port) {
  return new Promise((resolve) => {
    const socket = createConnection({ host: "127.0.0.1", port })
    const finish = (result) => {
      socket.destroy()
      resolve(result)
    }
    socket.once("connect", () => finish("connected"))
    socket.once("error", (error) => finish(error.code ?? "other_error"))
    socket.setTimeout(1500, () => finish("timeout"))
  })
}

function redirectOnlyFixture(client, receiverURL) {
  return client.pipe(
    HttpClient.mapRequest((request) => {
      if (request.url !== originalURL) throw new Error("unexpected outbound URL")
      return HttpClientRequest.setUrl(request, receiverURL)
    }),
  )
}

function sendEffect(receiverURL) {
  return Effect.gen(function* () {
    const client = yield* HttpClient.HttpClient
    const destinations = Notification.destinations(configured, redirectOnlyFixture(client, receiverURL))
    assert.equal(destinations.length, 1)
    return yield* destinations[0].provider.send(message)
  })
}

function withClient(effect) {
  return Effect.scoped(Effect.provide(effect, FetchHttpClient.layer))
}

async function runFailureCase({ id, respond, expectedReason, expectedCount, timeout = false }) {
  const requests = []
  let cancelObserved = false
  const server = Bun.serve({
    hostname: "127.0.0.1",
    port: 0,
    idleTimeout: 20,
    async fetch(request) {
      const record = { method: request.method, pathname: new URL(request.url).pathname, status: null }
      requests.push(record)
      const response = await respond(requests.length, () => {
        cancelObserved = true
      })
      record.status = response.status
      return response
    },
  })
  const receiverURL = `http://127.0.0.1:${server.port}${new URL(originalURL).pathname}`
  const started = performance.now()
  let result

  try {
    let failure
    try {
      failure = await Effect.runPromise(Effect.flip(withClient(sendEffect(receiverURL))))
    } catch {
      failure = undefined
    }
    const elapsedMs = performance.now() - started
    const safeReason = safeReasons.includes(failure?.reason) ? failure.reason : "unexpected"
    const serialized = failure ? JSON.stringify(failure) ?? "" : ""
    const redaction = {
      token: !serialized.includes(token),
      chatId: !serialized.includes(chatId),
      description: !serialized.includes(description),
    }
    result = {
      caseId: id,
      status: "expected_failure",
      reason: safeReason,
      receiverCount: requests.length,
      statuses: requests.map((request) => request.status),
      elapsedMs: Math.round(elapsedMs),
      redaction,
      ...(timeout ? { cancelObserved } : {}),
    }
    results.push(result)

    assert.ok(failure instanceof Notification.TransportError)
    assert.equal(failure.reason, expectedReason)
    assert.equal(requests.length, expectedCount)
    assert.ok(requests.every((request) => request.method === "POST" && request.pathname === `/bot${token}/sendMessage`))
    assert.deepEqual(redaction, { token: true, chatId: true, description: true })
    if (timeout) {
      assert.ok(elapsedMs >= 9500 && elapsedMs <= 12500)
    }
    return result
  } finally {
    server.stop(true)
    const refused = await connectionResult(server.port)
    if (result) result.listenerRefused = refused === "ECONNREFUSED"
    assert.equal(refused, "ECONNREFUSED")
  }
}

async function runSuccessRetryCase() {
  const requests = []
  const server = Bun.serve({
    hostname: "127.0.0.1",
    port: 0,
    idleTimeout: 20,
    fetch() {
      const status = requests.length === 0 ? 429 : 200
      requests.push(status)
      return Response.json(status === 429 ? { ok: false, parameters: { retry_after: 1 } } : { ok: true }, { status })
    },
  })
  const receiverURL = `http://127.0.0.1:${server.port}${new URL(originalURL).pathname}`
  const started = performance.now()
  let result

  try {
    await Effect.runPromise(withClient(sendEffect(receiverURL)))
    const elapsedMs = performance.now() - started
    assert.deepEqual(requests, [429, 200])
    assert.ok(elapsedMs >= 900 && elapsedMs <= 6000)
    result = { caseId: "NF04.retry_then_success", status: "success", receiverCount: requests.length, statuses: requests, elapsedMs: Math.round(elapsedMs) }
    results.push(result)
    return result
  } finally {
    server.stop(true)
    const refused = await connectionResult(server.port)
    if (result) result.listenerRefused = refused === "ECONNREFUSED"
    assert.equal(refused, "ECONNREFUSED")
  }
}

try {
  await runFailureCase({
    id: "NF01.http_401",
    expectedReason: "HTTP 401",
    expectedCount: 1,
    respond: () => Response.json({ ok: false, description }, { status: 401 }),
  })
  await runFailureCase({
    id: "NF01.telegram_rejected",
    expectedReason: "Telegram rejected request",
    expectedCount: 1,
    respond: () => Response.json({ ok: false, description }, { status: 200 }),
  })
  await runFailureCase({
    id: "NF02.malformed_body",
    expectedReason: "transport failure",
    expectedCount: 1,
    respond: () => new Response("{malformed", { status: 200, headers: { "content-type": "application/json" } }),
  })
  await runSuccessRetryCase()
  await runFailureCase({
    id: "NF03.repeated_429",
    expectedReason: "HTTP 429",
    expectedCount: 2,
    respond: () => Response.json({ ok: false, parameters: { retry_after: 1 } }, { status: 429 }),
  })
  await runFailureCase({
    id: "NF04.timeout",
    expectedReason: "timeout",
    expectedCount: 1,
    timeout: true,
    respond: (_count, onCancel) =>
      new Response(
        new ReadableStream({
          cancel() {
            onCancel()
          },
        }),
        { status: 200, headers: { "content-type": "application/json" } },
      ),
  })

  console.log(
    JSON.stringify({
      requirementIds: ["NF01", "NF02", "NF03", "NF04"],
      status: "passed",
      stages: results,
      gates: { localReceiverOnly: true, serializedFailureRedaction: true, ownedHangFixtureFinalized: true },
    }),
  )
} catch {
  console.log(
    JSON.stringify({
      requirementIds: ["NF01", "NF02", "NF03", "NF04"],
      status: "failed",
      stages: results,
      gates: { localReceiverOnly: true },
    }),
  )
  process.exitCode = 1
}
