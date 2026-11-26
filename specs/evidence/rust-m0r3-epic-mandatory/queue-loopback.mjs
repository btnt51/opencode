// Observe serializable queued public operations across two real client processes.
// Usage: bun --no-env-file queue-loopback.mjs ABS_PINNED_WORKTREE
const root = process.argv[2]
if (!root?.startsWith("/")) throw new Error("absolute pinned worktree required")
const revision = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
const hash = (bytes) => new Bun.CryptoHasher("sha256").update(bytes).digest("hex")
const { Effect, Layer, Cause } = await import(Bun.resolveSync("effect", root + "/packages/ai/src"))
const { Transcription } = await import(root + "/packages/ai/src/experimental.ts")
const { Video } = await import(root + "/packages/ai/src/video.ts")
const { Media } = await import(root + "/packages/ai/src/media.ts")
const providers = await import(root + "/packages/ai/src/providers.ts")
const { TranscriptionClient } = await import(root + "/packages/ai/src/transcription-client.ts")
const { VideoClient } = await import(root + "/packages/ai/src/video-client.ts")
const { RequestExecutor } = await import(root + "/packages/ai/src/route/executor.ts")
if (process.argv[3]) {
  const input = JSON.parse(process.argv[3])
  const API = input.kind === "transcription" ? Transcription : Video
  const Client = input.kind === "transcription" ? TranscriptionClient : VideoClient
  const model = providers[input.provider].configure({ apiKey: "fixture", baseURL: input.baseURL })[input.kind](input.model)
  const program = Effect.gen(function* () {
    if (input.phase === "start") {
      const audio = input.kind === "transcription" ? Media.bytes(yield* Effect.promise(() => Bun.file(root + "/packages/ai/test/fixtures/audio/hello.mp3").bytes()), "audio/mpeg") : undefined
      const job = yield* API.start(input.kind === "transcription" ? { model, audio, diarize: true }
        : { model, prompt: "A single red balloon drifting slowly upward against a clear blue sky.", duration: "3 seconds" })
      return { pid: process.pid, id: job.id, token: input.kind === "transcription" ? job.token : { id: job.id } }
    }
    const generation = input.kind === "transcription" ? yield* API.resume(model, input.token) : null
    const observations = []
    let snapshot = input.kind === "transcription" ? generation.snapshot : yield* API.status(model, input.token.id)
    for (let i = 0; i < 100; i++) {
      observations.push(snapshot)
      if (snapshot.status !== "running") break
      snapshot = input.kind === "transcription" ? (yield* generation.refresh()).snapshot : yield* API.status(model, input.token.id)
    }
    const response = yield* (input.kind === "transcription" ? generation.result() : API.result(model, input.token.id))
    const assets = []
    for (const asset of response.videos ?? []) {
      const bytes = yield* asset.bytes()
      assets.push({ mediaType: asset.mediaType, bytes: bytes.length, sha256: hash(bytes), expiresAt: asset.expiresAt })
    }
    const cancellation = yield* Effect.exit(input.kind === "transcription" ? generation.cancel() : API.cancel(model, input.token.id))
    return { pid: process.pid, snapshots: observations, text: response.text, assets,
      cancellation: cancellation._tag === "Success" ? { status: "success" } : { status: "failure", cause: Cause.pretty(cancellation.cause) } }
  }).pipe(Effect.provide(Client.layer.pipe(Layer.provideMerge(RequestExecutor.fetchLayer))))
  const result = await Effect.runPromise(Effect.exit(program))
  process.stdout.write(JSON.stringify(result._tag === "Success" ? { status: "success", value: result.value }
    : { status: "failure", cause: Cause.pretty(result.cause) }) + "\n")
  process.exit(0)
}
const head = Bun.spawnSync(["git", "-C", root, "rev-parse", "HEAD"])
if (head.exitCode !== 0 || head.stdout.toString().trim() !== revision) throw new Error("pinned HEAD mismatch")
const results = []
for (const scenario of [
  { route: "assemblyai-transcription", provider: "AssemblyAI", model: "universal-3-5-pro", kind: "transcription", cassette: "uploads-submits-and-polls-a-transcript" },
  { route: "xai-video", provider: "XAI", model: "grok-imagine-video-1.5", kind: "video", cassette: "generates-a-video" },
  { route: "google-interactions-video", provider: "Google", model: "gemini-omni-1.2-flash", kind: "video", cassette: "generates-a-video" },
]) {
  const path = root + "/packages/ai/test/fixtures/recordings/" + scenario.route + "/" + scenario.cassette + ".json"
  const bytes = await Bun.file(path).bytes()
  const cassette = JSON.parse(new TextDecoder().decode(bytes))
  const interactions = cassette.interactions.filter((item) => item.transport === "http")
  const requests = []
  const cursors = new Map()
  const server = Bun.serve({ hostname: "127.0.0.1", port: 0, async fetch(request) {
    const url = new URL(request.url)
    const body = new Uint8Array(await request.arrayBuffer())
    const key = request.method + " " + url.pathname
    const options = interactions.filter((item) => item.request.method === request.method && new URL(item.request.url).pathname === url.pathname)
    const cursor = cursors.get(key) ?? 0
    const chosen = options[Math.min(cursor, options.length - 1)]
    cursors.set(key, cursor + 1)
    requests.push({ method: request.method, path: url.pathname, bodyBytes: body.length, bodySHA256: hash(body),
      authorization: request.headers.get("authorization") ? "[SYNTHETIC-REDACTED]" : null,
      cassetteInteraction: chosen ? interactions.indexOf(chosen) : null })
    if (!chosen && scenario.route === "google-interactions-video" && request.method === "POST" && /^\/v1beta\/interactions\/[^/]+\/cancel$/.test(url.pathname)) {
      requests.at(-1).controlledLocalAcknowledgement = {
        status: 204, source: "packages/ai/src/protocols/google-interactions-video.ts:255",
        scope: "Deliberate owned listener acknowledgement of the exact declared cancel method/path; not a recorded or live cloud cancellation result.",
      }
      return new Response(null, { status: 204 })
    }
    if (!chosen) return Response.json({ error: "No retained cassette interaction", method: request.method, path: url.pathname }, { status: 404 })
    let responseBody = chosen.response.body ?? ""
    const contentType = chosen.response.headers["content-type"] ?? ""
    if (contentType.includes("json")) responseBody = responseBody.replace(/https?:\/\/[^"\s\\]+/g, (value) => {
      const original = new URL(value)
      return "http://127.0.0.1:" + server.port + original.pathname + original.search
    })
    return new Response(chosen.response.bodyEncoding === "base64" ? Buffer.from(responseBody, "base64") : responseBody,
      { status: chosen.response.status, headers: Object.fromEntries(Object.entries(chosen.response.headers).filter(([key]) =>
        !["content-length", "content-encoding", "transfer-encoding"].includes(key.toLowerCase()))) })
  } })
  const baseURL = "http://127.0.0.1:" + server.port + (scenario.provider === "XAI" ? "/v1" : scenario.provider === "Google" ? "/v1beta" : "")
  const execute = async (phase, token) => {
    const child = Bun.spawn([process.execPath, "--no-env-file", import.meta.path, root,
      JSON.stringify({ ...scenario, phase, token, baseURL })], { stdout: "pipe", stderr: "pipe" })
    const [stdout, stderr, exitCode] = await Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text(), child.exited])
    return { exitCode, reaped: true, stderr, outcome: JSON.parse(stdout) }
  }
  const start = await execute("start")
  const resume = start.outcome.status === "success" ? await execute("resume", JSON.parse(JSON.stringify(start.outcome.value.token))) : null
  const connectionState = { pendingRequests: server.pendingRequests, pendingWebSockets: server.pendingWebSockets }
  await server.stop(true)
  results.push({ ...scenario, revision, cassette: { path: path.slice(root.length + 1), sha256: hash(bytes), metadata: cassette.metadata },
    start, resume, requests, connectionState, stoppedOwnedListener: true,
    scope: "Distinct real client processes sharing serialized public token/job ID, actual owned HTTP fixture listener; retained response URLs rewritten only to owned loopback, no live provider job/cancellation claim." })
}
process.stdout.write(JSON.stringify({ revision, programSHA256: hash(await Bun.file(import.meta.path).bytes()), results }) + "\n")
