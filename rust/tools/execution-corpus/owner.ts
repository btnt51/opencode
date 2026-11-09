import { mkdir, realpath } from "node:fs/promises"
import { join } from "node:path"
import { createRequire } from "node:module"
import { installProvenance } from "./provenance"
import { json, request } from "./evidence"
console.log = console.error
const directory = process.env.OPENCODE_TEST_HOME!
await Promise.all(
  ["project", "configuration", "config", "data", "cache", "state"].map((name) =>
    mkdir(join(directory, name), { recursive: true }),
  ),
)
const emit = (value: unknown) => process.stdout.write(JSON.stringify(value) + "\n")
let startupStage = "provenance-install"
const { provenance, sdk } = await (async () => {
  const provenance = installProvenance(process.env.M0G_BASELINE_ROOT!)
  const require = createRequire(join(process.env.M0G_BASELINE_ROOT!, "packages/sdk/package.json"))
  startupStage = "sdk-import"
  const { OpenCode } = await import(provenance.verify(require.resolve("@opencode/sdk")))
  startupStage = "sdk-create"
  const options = JSON.parse(process.env.M0G_OPTIONS!)
  const sdk = await OpenCode.create({
    ...options,
    plugins: [
      {
        id: "execution-corpus-passive",
        async setup(context: {
          session: {
            hook: (name: string, callback: (input: Record<string, unknown>) => Promise<void>) => Promise<unknown>
          }
        }) {
          await Promise.all(
            ["context", "model.request", "http.request"].map((hook) =>
              context.session.hook(hook, async (input) => {
                emit({
                  type: "hook",
                  request: {
                    hook,
                    sessionID: input.sessionID,
                    agent: input.agent,
                    model: input.model,
                    kind: input.kind,
                  },
                  loaded: provenance.entries(),
                  response:
                    hook === "http.request"
                      ? { ...input, request: (await request(input.request as Request)).value }
                      : json(input),
                })
              }),
            ),
          )
        },
      },
    ],
  })
  return { provenance, sdk }
})().catch((error: unknown) => {
  const message = error instanceof Error ? error.message : ""
  const code = message.match(/BASELINE_(?:IMPORT_ESCAPE|DIRTY|IDENTITY)/)?.[0] ?? "BOOTSTRAP_FAILED"
  const source = message.match(/source=[a-zA-Z0-9._/@+?\-]+/)?.[0]
  const reason = message.match(/reason=[a-z-]+/)?.[0]
  const name = error instanceof Error && /^[a-zA-Z]+$/.test(error.name) ? error.name : "Error"
  emit({
    type: "bootstrap-error",
    code,
    message: [`owner startup failed stage=${startupStage}`, `error_name=${name}`, source, reason]
      .filter(Boolean)
      .join(" "),
  })
  throw new Error("BOOTSTRAP_FAILED")
})
const executable = await realpath(process.execPath)
emit({
  type: "ready",
  pid: process.pid,
  bun: {
    path: executable,
    version: Bun.version,
    sha256: new Bun.CryptoHasher("sha256").update(await Bun.file(executable).arrayBuffer()).digest("hex"),
  },
  loaded: provenance.entries(),
})
for await (const line of console) {
  const command = JSON.parse(line)
  try {
    const input = command.input
    const result =
      command.method === "create"
        ? await sdk.session.create(input)
        : command.method === "prompt"
          ? await sdk.session.prompt(input)
          : command.method === "wait"
            ? await sdk.session.wait(input)
            : command.method === "context"
              ? await sdk.session.context(input)
              : command.method === "inbox"
                ? await sdk.session.inbox.list(input)
                : command.method === "log"
                  ? await (async () => {
                      const events = []
                      for await (const event of sdk.session.log({ ...input, follow: false })) events.push(event)
                      return events
                    })()
                  : await sdk.close()
    emit({ type: "reply", id: command.id, response: json(result), loaded: provenance.entries() })
    if (command.method === "close") break
  } catch {
    emit({ type: "reply", id: command.id, error: "public SDK operation failed", loaded: provenance.entries() })
  }
}
