import path from "node:path"
import { realpath, stat } from "node:fs/promises"
import { DateTime, Effect } from "effect"
import { FetchHttpClient, HttpClient, HttpClientRequest } from "effect/unstable/http"

function option(args: string[], name: string) {
  const index = args.indexOf(name)
  const value = args[index + 1]
  if (index === -1 || !value || value.startsWith("--")) throw new Error(`Missing ${name}`)
  return value
}

function requireLocalBase(value: string) {
  const baseUrl = new URL(value)
  if (
    baseUrl.protocol !== "http:" ||
    baseUrl.hostname !== "127.0.0.1" ||
    !baseUrl.port ||
    baseUrl.username ||
    baseUrl.password ||
    baseUrl.pathname !== "/" ||
    baseUrl.search ||
    baseUrl.hash
  )
    throw new Error("Base URL must be an exact loopback HTTP origin")
  return baseUrl
}

async function consumerFetch(
  baseUrl: URL,
  requests: object[],
  authorization: string,
): Promise<typeof globalThis.fetch> {
  return async (input, init) => {
    const request = new Request(input, init)
    const target = new URL(request.url)
    if (target.origin !== baseUrl.origin) throw new Error("SDK request escaped the supplied local origin")
    const response = await globalThis.fetch(request, { redirect: "error" })
    requests.push({
      method: request.method,
      path: target.pathname,
      status: response.status,
      authorizationPresent: request.headers.get("authorization") === authorization,
    })
    return response
  }
}

function normalizedPromiseSession(info: {
  id: string
  title?: string
  location: { directory: string }
  time: { created: number }
}) {
  return {
    id: info.id,
    title: info.title ?? null,
    directory: info.location.directory,
    createdMilliseconds: info.time.created,
  }
}

const args = process.argv.slice(2)
const baseUrl = requireLocalBase(option(args, "--base-url"))
const workspace = await realpath(option(args, "--owned-workspace"))
const workspaceInfo = await stat(workspace)
if (!workspaceInfo.isDirectory()) throw new Error("Owned workspace must be a directory")
const ownedRoot = process.env.OPENCODE_TEST_ROOT
if (!ownedRoot) throw new Error("Owned OPENCODE_TEST_ROOT is required")
const relativeWorkspace = path.relative(await realpath(ownedRoot), workspace)
if (
  !relativeWorkspace ||
  relativeWorkspace === ".." ||
  relativeWorkspace.startsWith(`..${path.sep}`) ||
  path.isAbsolute(relativeWorkspace)
)
  throw new Error("Owned workspace must be a child of OPENCODE_TEST_ROOT")
const password = process.env.OPENCODE_PASSWORD
if (!password) throw new Error("Synthetic OPENCODE_PASSWORD is required")

const authorization = `Basic ${btoa(`opencode:${password}`)}`
const promiseModule = await import("@opencode/client/promise")
const effectModule = await import("@opencode/client/effect")
const promiseRequests: object[] = []
const promise = promiseModule.OpenCode.make({
  baseUrl: baseUrl.toString(),
  headers: { authorization },
  fetch: await consumerFetch(baseUrl, promiseRequests, authorization),
})
const promiseInput = {
  id: "ses_sdk_promise",
  title: "SDK Promise",
  location: { directory: workspace },
}
const promiseCreated = await promise.session.create(promiseInput)
const promiseLoaded = await promise.session.get({ sessionID: promiseCreated.id })
const promiseConsumer = {
  id: "SC-PROMISE",
  package: "@opencode/client/promise",
  version: "2.0.16",
  mode: "promise",
  input: { id: promiseInput.id, title: promiseInput.title, directory: workspace },
  created: normalizedPromiseSession(promiseCreated),
  loaded: normalizedPromiseSession(promiseLoaded),
  requests: promiseRequests,
}

const effectRequests: object[] = []
const effectFetch = await consumerFetch(baseUrl, effectRequests, authorization)
const effectInput = {
  id: effectModule.Session.ID.make("ses_sdk_effect"),
  title: "SDK Effect",
  location: { directory: effectModule.AbsolutePath.make(workspace) },
}
const effectConsumer = await Effect.runPromise(
  Effect.gen(function* () {
    const httpClient = yield* HttpClient.HttpClient
    const authenticated = HttpClient.mapRequest(
      httpClient,
      HttpClientRequest.setHeader("authorization", authorization),
    )
    const client = yield* effectModule.OpenCode.make({ baseUrl }).pipe(
      Effect.provideService(HttpClient.HttpClient, authenticated),
    )
    const created = yield* client.session.create(effectInput)
    const loaded = yield* client.session.get({ sessionID: created.id })
    const normalize = (info: typeof created) => ({
      id: info.id,
      title: info.title ?? null,
      directory: info.location.directory,
      createdMilliseconds: DateTime.toEpochMillis(info.time.created),
    })
    return {
      id: "SC-EFFECT",
      package: "@opencode/client/effect",
      version: "2.0.16",
      mode: "effect",
      input: { id: effectInput.id, title: effectInput.title, directory: workspace },
      created: normalize(created),
      loaded: normalize(loaded),
      requests: effectRequests,
    }
  }).pipe(
    Effect.provide(FetchHttpClient.layer),
    Effect.provideService(FetchHttpClient.Fetch, effectFetch),
  ),
)

process.stdout.write(JSON.stringify({ consumers: [promiseConsumer, effectConsumer] }) + "\n")
