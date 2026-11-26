// Production evidence recorder: retained cassette bytes over an owned HTTP socket.
// Usage: bun --no-env-file media-loopback.mjs ABS_PINNED_WORKTREE
const root = process.argv[2]
if (!root?.startsWith("/")) throw new Error("absolute pinned worktree required")
const revision = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
const head = Bun.spawnSync(["git", "-C", root, "rev-parse", "HEAD"])
if (head.exitCode !== 0 || head.stdout.toString().trim() !== revision) throw new Error("pinned HEAD mismatch")
const { Effect, Layer, Stream } = await import(Bun.resolveSync("effect", root + "/packages/ai/src"))
const { Speech, Transcription } = await import(root + "/packages/ai/src/experimental.ts")
const { Image } = await import(root + "/packages/ai/src/image.ts")
const { Media } = await import(root + "/packages/ai/src/media.ts")
const providers = await import(root + "/packages/ai/src/providers.ts")
const { SpeechClient } = await import(root + "/packages/ai/src/speech-client.ts")
const { TranscriptionClient } = await import(root + "/packages/ai/src/transcription-client.ts")
const { ImageClient } = await import(root + "/packages/ai/src/image-client.ts")
const { RequestExecutor } = await import(root + "/packages/ai/src/route/executor.ts")
const hash = (bytes) => new Bun.CryptoHasher("sha256").update(bytes).digest("hex")
const records = []
const routes = [
  ["cartesia-speech", "Cartesia", "sonic-3", "streams-speech-with-timestamps"],
  ["deepgram-speech", "Deepgram", "aura-2-thalia-en", "streams-speech"],
  ["elevenlabs-speech", "ElevenLabs", "eleven_flash_v2_5", "streams-speech-with-timestamps"],
  ["google-speech", "Google", "gemini-2.5-flash-preview-tts", "streams-speech"],
  ["openai-speech", "OpenAI", "gpt-4o-mini-tts", "streams-speech"],
  ["openai-images", "OpenAI", "gpt-image-1", "streams-a-partial-image-before-the-final-image", "image"],
  ["openai-transcription", "OpenAI", "gpt-4o-mini-transcribe", "streams-text-deltas", "transcription"],
  ["google-transcription", "Google", "gemini-3.5-transcribe", "streams-speaker-turns", "transcription"],
]
for (const [route, provider, modelID, preferred, modality = "speech"] of routes) {
  const directory = root + "/packages/ai/test/fixtures/recordings/" + route
  const paths = Array.from(new Bun.Glob("*.json").scanSync({ cwd: directory })).sort()
  const name = paths.includes(preferred + ".json") ? preferred + ".json" : paths.find((path) => path.startsWith("streams-"))
  if (!name) throw new Error("retained stream cassette unavailable: " + route)
  const path = directory + "/" + name
  const cassetteBytes = await Bun.file(path).bytes()
  const cassette = JSON.parse(new TextDecoder().decode(cassetteBytes))
  const interaction = cassette.interactions.find((item) => item.transport === "http")
  if (!interaction) throw new Error("HTTP interaction unavailable: " + route)
  const requestBody = interaction.request.body?.startsWith("{") ? JSON.parse(interaction.request.body) : {}
  const originalURL = new URL(interaction.request.url)
  const voice = typeof requestBody.voice === "string" ? requestBody.voice
    : requestBody.voice?.id ?? originalURL.pathname.match(/text-to-speech\/([^/]+)/)?.[1]
  for (const mode of ["normal", "take-first-event"]) {
    const requests = []
    const lifecycle = { pulls: 0, emittedBytes: 0, eof: false, cancelled: false, cancellationReason: null }
    const responseBody = interaction.response.bodyEncoding === "base64"
      ? Uint8Array.from(Buffer.from(interaction.response.body, "base64"))
      : new TextEncoder().encode(interaction.response.body ?? "")
    const server = Bun.serve({
      hostname: "127.0.0.1", port: 0,
      async fetch(request) {
        const bytes = new Uint8Array(await request.arrayBuffer())
        requests.push({ method: request.method, path: new URL(request.url).pathname,
          headers: Object.fromEntries(Array.from(request.headers).map(([key, value]) =>
            [key, ["authorization", "x-api-key", "xi-api-key"].includes(key) ? "[SYNTHETIC-REDACTED]" : value])),
          body: new TextDecoder().decode(bytes), bodySHA256: hash(bytes) })
        const stream = new ReadableStream({
          async pull(controller) {
            lifecycle.pulls++
            await Bun.sleep(3)
            if (lifecycle.cancelled) return
            const next = Math.min(responseBody.length, lifecycle.emittedBytes + 2048)
            if (next === lifecycle.emittedBytes) {
              lifecycle.eof = true
              controller.close()
              return
            }
            controller.enqueue(responseBody.slice(lifecycle.emittedBytes, next))
            lifecycle.emittedBytes = next
          },
          cancel(reason) {
            lifecycle.cancelled = true
            lifecycle.cancellationReason = String(reason)
          },
        })
        return new Response(stream, { status: interaction.response.status,
          headers: Object.fromEntries(Object.entries(interaction.response.headers).filter(([key]) =>
            !["content-length", "content-encoding", "transfer-encoding"].includes(key.toLowerCase()))) })
      },
    })
    const baseURL = "http://127.0.0.1:" + server.port + (provider === "Google" ? "/v1beta" : provider === "OpenAI" ? "/v1" : "")
    const model = providers[provider].configure({ apiKey: "fixture", baseURL })[modality](modelID)
    const Client = modality === "image" ? ImageClient : modality === "transcription" ? TranscriptionClient : SpeechClient
    const API = modality === "image" ? Image : modality === "transcription" ? Transcription : Speech
    const layer = Client.layer.pipe(Layer.provide(RequestExecutor.fetchLayer))
    const audio = modality === "transcription" ? Media.bytes(await Bun.file(root + "/packages/ai/test/fixtures/audio/hello.mp3").bytes(), "audio/mpeg") : undefined
    const input = { model,
      ...(modality === "image" ? { prompt: requestBody.prompt ?? "A red square." }
        : modality === "transcription" ? { audio, ...(provider === "Google" ? { diarize: true } : {}) }
        : { text: requestBody.input ?? requestBody.transcript ?? requestBody.text ?? "Hello from OpenCode." }),
      ...(voice ? { voice } : {}),
      ...(requestBody.add_timestamps || name.includes("timestamps") ? { timestamps: true } : {}),
      ...(requestBody.response_format ? { format: requestBody.response_format } : {}),
    }
    const stream = API.stream(input)
    const program = Effect.gen(function* () {
      const events = Array.from(yield* Stream.runCollect(mode === "normal" ? stream : stream.pipe(Stream.take(1))))
      const observations = []
      for (const event of events) {
        if (event.type === "audio-delta") observations.push({ type: event.type, bytes: event.chunk.length, sha256: hash(event.chunk) })
        if (event.type === "timestamps") observations.push({ type: event.type, count: event.items.length, items: event.items.slice(0, 3) })
        if (event.type === "finish" && event.audio) {
          const audio = yield* event.audio.bytes()
          observations.push({ type: event.type, bytes: audio.length, sha256: hash(audio), mediaType: event.audio.mediaType })
        }
        if (event.type === "finish" && !event.audio) observations.push({ type: event.type, text: event.text,
          segments: event.segments, images: event.images?.map((image) => ({ mediaType: image.mediaType, sourceType: image.source.type })) })
        if (!["audio-delta", "timestamps", "finish"].includes(event.type)) observations.push({ type: event.type,
          delta: event.delta, segment: event.segment, index: event.index })
      }
      return observations
    }).pipe(Effect.provide(layer))
    const result = await Effect.runPromise(Effect.exit(program))
    await Bun.sleep(30)
    const connectionStateBeforeStop = { pendingRequests: server.pendingRequests, pendingWebSockets: server.pendingWebSockets }
    await server.stop(true)
    records.push({ route, mode, revision, cassette: { path: path.slice(root.length + 1), sha256: hash(cassetteBytes), metadata: cassette.metadata },
      fixtureResponse: { status: interaction.response.status, headers: interaction.response.headers,
        bytes: responseBody.length, sha256: hash(responseBody) },
      requests, lifecycle, connectionStateBeforeStop, stoppedOwnedListener: true,
      result: result._tag === "Success" ? { status: "success", events: result.value }
        : { status: "failure", cause: String(result.cause) },
      scope: "Actual owned loopback HTTP transport carrying retained provider response bytes; no live cloud call, provider cancellation result or persistence inference." })
  }
}
// A separate real URL asset read records credential forwarding and materialization.
const assetRequests = []
const assetBytes = new TextEncoder().encode("owned-materialized-asset")
const assetServer = Bun.serve({ hostname: "127.0.0.1", port: 0, fetch(request) {
  assetRequests.push({ path: new URL(request.url).pathname, authorization: request.headers.get("authorization") })
  return new Response(assetBytes, { headers: { "content-type": "application/octet-stream" } })
} })
const asset = Media.url("http://127.0.0.1:" + assetServer.port + "/asset", { headers: { authorization: "Bearer fixture" }, expiresAt: Date.now() + 60000 })
const materialized = await Effect.runPromise(asset.bytes().pipe(Effect.provide(RequestExecutor.fetchLayer)))
await assetServer.stop(true)
process.stdout.write(JSON.stringify({ revision, programSHA256: hash(await Bun.file(import.meta.path).bytes()), records, asset: { requests: assetRequests, bytes: materialized.length,
  sha256: hash(materialized), stoppedOwnedListener: true, scope: "Actual local authenticated asset fetch; no provider-issued URL expiry claim." } }) + "\n")
