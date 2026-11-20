import assert from "node:assert/strict"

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

const token = "synthetic-notification-token"
const originalURL = `https://api.telegram.org/bot${token}/sendMessage`
const session = {
  id: Session.ID.make("ses_fixture"),
  title: "Fixture",
  projectID: Project.ID.make("prj_fixture"),
  location: Location.Ref.make({ directory: "/owned/project" }),
}
const configuration = {
  personal: { type: "telegram", botToken: token, chatId: "fixture-chat" },
  disabled: { type: "telegram", botToken: token, chatId: "fixture-chat", enabled: false },
}
const observed = []

function rewriteOnlyFixture(client, receiverURL) {
  return client.pipe(
    HttpClient.mapRequest((request) => {
      if (request.url !== originalURL) throw new Error("unexpected outbound URL")
      return HttpClientRequest.setUrl(request, receiverURL)
    }),
  )
}

const asyncRuntime = (work) =>
  Effect.scoped(Effect.provide(Effect.gen(work), FetchHttpClient.layer))

try {
  const received = []
  const server = Bun.serve({
    hostname: "127.0.0.1",
    port: 0,
    async fetch(request) {
      received.push({ method: request.method, pathname: new URL(request.url).pathname, body: await request.json() })
      return Response.json({ ok: true })
    },
  })
  const receiverURL = `http://127.0.0.1:${server.port}${new URL(originalURL).pathname}`

  try {
    await Effect.runPromise(
      asyncRuntime(function* () {
        const client = yield* HttpClient.HttpClient
        const destinations = Notification.destinations(configuration, rewriteOnlyFixture(client, receiverURL))
        assert.equal(destinations.length, 1)
        assert.deepEqual(destinations[0].events, {
          attention: true,
          completed: true,
          completedAfter: 0,
          failed: true,
          retry: false,
        })

        const messages = [
          { kind: "attention", subject: "permission", firstLine: "OpenCode: Permission requested" },
          { kind: "attention", subject: "form", firstLine: "OpenCode: Input requested" },
          { kind: "completed", firstLine: "OpenCode: Execution succeeded" },
          { kind: "failed", firstLine: "OpenCode: Execution failed" },
        ]

        for (const message of messages) {
          yield* destinations[0].provider.send({
            kind: message.kind,
            ...(message.subject ? { subject: message.subject } : {}),
            session,
          })
          assert.deepEqual(received[received.length - 1], {
            method: "POST",
            pathname: `/bot${token}/sendMessage`,
            body: {
              chat_id: "fixture-chat",
              text: [message.firstLine, "Session: Fixture", "Project: project"].join("\n"),
            },
          })
        }
      }),
    )
    assert.equal(received.length, 4)
    observed.push({ enabledDeliveries: received.length })
  } finally {
    server.stop(true)
  }

  const disabledOnly = { disabled: configuration.disabled }
  const disabledReceived = []
  const disabledServer = Bun.serve({
    hostname: "127.0.0.1",
    port: 0,
    fetch() {
      disabledReceived.push(true)
      return Response.json({ ok: true })
    },
  })
  const disabledReceiverURL = `http://127.0.0.1:${disabledServer.port}${new URL(originalURL).pathname}`

  try {
    const destinationCount = await Effect.runPromise(
      asyncRuntime(function* () {
        const client = yield* HttpClient.HttpClient
        const destinations = Notification.destinations(disabledOnly, rewriteOnlyFixture(client, disabledReceiverURL))
        assert.equal(destinations.length, 0)
        return destinations.length
      }),
    )
    assert.equal(destinationCount, 0)
    assert.equal(disabledReceived.length, 0)
    observed.push({ disabledDestinations: destinationCount, disabledDeliveries: disabledReceived.length })
  } finally {
    disabledServer.stop(true)
  }

  console.log(
    JSON.stringify({
      requirementIds: ["ND01", "ND02", "ND03", "ND04"],
      counts: observed,
      gates: { privateReceiverOnly: true, disabledNoDelivery: true },
    }),
  )
} catch {
  console.log(
    JSON.stringify({
      requirementIds: ["ND01", "ND02", "ND03", "ND04"],
      status: "failed",
      gates: { privateReceiverOnly: true },
    }),
  )
  process.exitCode = 1
}
