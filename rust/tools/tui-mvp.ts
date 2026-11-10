import { join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { mkdir } from "node:fs/promises"

async function main() {
  const root = fileURLToPath(new URL("../../", import.meta.url))
  const args = Bun.argv.slice(2)
  const usage =
    "Usage: bun --no-env-file rust/tools/tui-mvp.ts [--demo] --db ABS_FILE --directory ABS_DIR [--session ID] [--prompt TEXT] [--model NAME] [--base-url URL]"
  if (args.length === 1 && args[0] === "--help") {
    console.log(usage)
    process.exit(0)
  }
  const options = new Map<string, string>()
  let demo = false
  for (let i = 0; i < args.length; i++) {
    const key = args[i]!
    if (key === "--demo" && !demo) {
      demo = true
      continue
    }
    if (
      !["--db", "--directory", "--session", "--prompt", "--model", "--base-url"].includes(key) ||
      options.has(key) ||
      !args[i + 1] ||
      args[i + 1]!.startsWith("--")
    ) {
      console.error(usage)
      process.exit(2)
    }
    options.set(key, args[++i]!)
  }
  if (!["--db", "--directory"].every((key) => options.get(key)?.startsWith("/"))) {
    console.error(usage)
    process.exit(2)
  }
  if (!demo && (!options.get("--model") || !process.env.OPENROUTER_API_KEY)) {
    console.error("Live mode requires --model and OPENROUTER_API_KEY")
    process.exit(1)
  }
  const bun = process.env.OPENCODE_BUN ?? process.execPath
  const binary = process.env.OPENCODE_RUST_BIN ?? join(root, "rust/target/release/opencode-rust")
  const host = process.env.OPENCODE_BRIDGE_HOST ?? join(root, "rust/bridge-host/main.ts")
  const entry = process.env.OPENCODE_TUI_ENTRY ?? join(root, "packages/cli/src/index.ts")
  const cwd = process.env.OPENCODE_TUI_CWD ?? join(root, "packages/cli")
  const directory = options.get("--directory")!
  const database = options.get("--db")!
  const storage = resolve(database, "..")
  await mkdir(storage, { recursive: true })
  if (!(await Bun.file(binary).exists()))
    throw new Error("Build the Rust release binary or set OPENCODE_RUST_BIN first")
  const token = process.env.OPENCODE_RUST_HTTP_TOKEN ?? crypto.randomUUID().replaceAll("-", "")
  let provider: ReturnType<typeof Bun.serve> | undefined
  let server: Pick<ReturnType<typeof Bun.spawn>, "kill" | "exited"> | undefined
  let tui: ReturnType<typeof Bun.spawn> | undefined
  let stopping: Promise<void> | undefined
  const cleanup = () => {
    if (stopping) return stopping
    provider?.stop(true)
    stopping = Promise.all(
      [tui, server].map(async (child) => {
        if (!child) return
        child.kill()
        const deadline = setTimeout(() => child.kill("SIGKILL"), 10_000)
        try {
          await child.exited
        } finally {
          clearTimeout(deadline)
        }
      }),
    ).then(() => undefined)
    return stopping
  }
  const interrupt = () => {
    void cleanup()
  }
  process.on("SIGINT", interrupt)
  process.on("SIGTERM", interrupt)
  try {
    provider = demo
      ? Bun.serve({
          hostname: "127.0.0.1",
          port: 0,
          async fetch(request) {
            if (request.method !== "POST" || new URL(request.url).pathname !== "/v1/chat/completions")
              return new Response("Not found", { status: 404 })
            const body = (await request.json()) as { messages?: { role: string; content: string }[] }
            const text =
              "Rust TUI demo: " + (body.messages?.findLast((message) => message.role === "user")?.content ?? "")
            return new Response(
              new ReadableStream({
                async start(controller) {
                  const encoder = new TextEncoder()
                  for (const chunk of text.match(/.{1,6}/gs) ?? []) {
                    controller.enqueue(
                      encoder.encode(
                        `data: ${JSON.stringify({ choices: [{ index: 0, delta: { content: chunk }, finish_reason: null }] })}\n\n`,
                      ),
                    )
                    await Bun.sleep(80)
                  }
                  controller.enqueue(
                    encoder.encode(
                      `data: ${JSON.stringify({ choices: [{ index: 0, delta: {}, finish_reason: "stop" }] })}\n\ndata: [DONE]\n\n`,
                    ),
                  )
                  controller.close()
                },
              }),
              { headers: { "content-type": "text/event-stream" } },
            )
          },
        })
      : undefined
    const base = provider
      ? `http://127.0.0.1:${provider.port}/v1`
      : (options.get("--base-url") ?? "https://openrouter.ai/api/v1")
    if (!base) throw new Error("Set OPENCODE_RUST_BASE_URL or use --demo")
    const command = [
      binary,
      "serve",
      "--tui-compat",
      "on",
      "--tool-policy",
      "none",
      "--db",
      database,
      "--directory",
      directory,
      "--base-url",
      base,
      "--model",
      options.get("--model") ?? "demo",
      "--bun",
      bun,
      "--host",
      host,
    ]
    if (process.env.OPENROUTER_API_KEY) command.push("--allow-provider-env", "OPENROUTER_API_KEY")
    const native = Bun.spawn(command, {
      env: { ...process.env, OPENCODE_RUST_HTTP_TOKEN: token },
      stdin: "ignore",
      stdout: "pipe",
      stderr: "inherit",
    })
    server = native
    const reader = native.stdout.getReader()
    let output = ""
    const deadline = setTimeout(() => native.kill(), 75_000)
    let url: string | undefined
    try {
      while (!url) {
        const chunk = await reader.read()
        if (chunk.done) throw new Error("Native server stopped before ready")
        output += new TextDecoder().decode(chunk.value)
        const lines = output.split("\n")
        output = lines.pop() ?? ""
        for (const line of lines) {
          const ready = JSON.parse(line) as { event?: string; url?: string }
          if (ready.event === "ready") url = ready.url
        }
      }
    } finally {
      clearTimeout(deadline)
      reader.releaseLock()
    }
    if (stopping) throw new Error("Launcher interrupted")
    const preload = process.env.OPENCODE_TUI_PRELOAD
    tui = Bun.spawn(
      [
        bun,
        "--no-env-file",
        ...(preload ? ["--preload", preload] : []),
        entry,
        "--server",
        url,
        ...(options.has("--session") ? ["--session", options.get("--session")!] : []),
        ...(options.has("--prompt") ? ["--prompt", options.get("--prompt")!] : []),
        directory,
      ],
      {
        cwd,
        env: { ...process.env, OPENCODE_PASSWORD: token },
        stdin: "inherit",
        stdout: "inherit",
        stderr: "inherit",
      },
    )
    process.exitCode = await tui.exited
  } finally {
    await cleanup()
    process.off("SIGINT", interrupt)
    process.off("SIGTERM", interrupt)
  }
}
main().catch(() => {
  console.error("Rust TUI launcher failed; check runtime paths and native server configuration")
  process.exitCode = 1
})
