import { constants } from "node:fs"
import { access, chmod, mkdir, realpath, stat, writeFile } from "node:fs/promises"
import { isAbsolute, join } from "node:path"

async function main() {
  const options = new Map<string, string>()
  const args = Bun.argv.slice(2)
  for (let index = 0; index < args.length; index++) {
    const key = args[index]
    if (!["--real-bun", "--output-dir"].includes(key) || options.has(key) || !args[index + 1] || !isAbsolute(args[index + 1])) throw new Error("required unique absolute --real-bun and --output-dir")
    options.set(key, args[++index])
  }
  if (options.size !== 2) throw new Error("required absolute --real-bun and --output-dir")
  const bun = await realpath(options.get("--real-bun")!)
  if (!(await stat(bun)).isFile()) throw new Error("Bun executable unavailable")
  await access(bun, constants.R_OK | constants.X_OK)
  await mkdir(options.get("--output-dir")!, { recursive: true })
  const directory = await realpath(options.get("--output-dir")!)
  const fixtures = Object.fromEntries(await Promise.all((["operational", "cleanup"] as const).map(async (kind) => {
    const path = join(directory, kind + "-wrapper")
    const marker = join(directory, kind + ".triggered")
    const ledger = join(directory, kind + ".pids.jsonl")
    const source = `#!${bun} --no-env-file
import { appendFileSync, closeSync, openSync, writeFileSync } from "node:fs"
const configuration = ${JSON.stringify({ kind, bun, marker, ledger })}
const token = crypto.randomUUID()
const record = (role, pid, phase, exit_code = null) => appendFileSync(configuration.ledger, JSON.stringify({ token, role, pid, phase, exit_code }) + "\\n")
record("wrapper", process.pid, "start")
process.on("exit", (code) => record("wrapper", process.pid, "exit", code))
const child = Bun.spawn([configuration.bun, ...Bun.argv.slice(2)], { cwd: process.cwd(), env: process.env, stdin: "inherit", stdout: "pipe", stderr: "pipe" })
record("child", child.pid, "start")
const eligible = process.env.M0F_CASE === "M0F01"
let cleanupFailure = false
const once = () => {
  try {
    const descriptor = openSync(configuration.marker, "wx", 0o600)
    try { writeFileSync(descriptor, token + "\\n") } finally { closeSync(descriptor) }
    return true
  } catch (error) {
    if (error.code === "EEXIST") return false
    throw error
  }
}
const write = (stream, bytes) => new Promise((resolve, reject) => stream.write(bytes, (error) => error ? reject(error) : resolve()))
const output = async () => {
  let pending = ""
  const decoder = new TextDecoder()
  for await (const bytes of child.stdout) {
    if (!eligible) { await write(process.stdout, bytes); continue }
    pending += decoder.decode(bytes, { stream: true })
    while (pending.includes("\\n")) {
      const index = pending.indexOf("\\n")
      const line = pending.slice(0, index + 1)
      pending = pending.slice(index + 1)
      let frame
      try { frame = JSON.parse(line) } catch {}
      await write(process.stdout, line)
      const operation = frame?.type === "operation" ? frame.value : null
      if (configuration.kind === "operational" && operation?.kind === "http" && operation.request?.method === "GET" && operation.request.url?.endsWith("/instructions/entries") && operation.response?.status === 200 && once()) child.kill("SIGKILL")
      if (configuration.kind === "cleanup" && frame?.type === "cleanup" && frame.value?.scopes_closed === true && frame.value?.resources_closed === true && once()) cleanupFailure = true
    }
  }
  if (pending) await write(process.stdout, pending)
}
const errors = async () => { for await (const bytes of child.stderr) await write(process.stderr, bytes) }
try {
  const [code] = await Promise.all([child.exited, output(), errors()])
  record("child", child.pid, "exit", code)
  process.exit(cleanupFailure ? 1 : code)
} catch {
  child.kill("SIGKILL")
  const code = await child.exited
  record("child", child.pid, "exit", code)
  process.exit(1)
}
`
    await writeFile(path, source, { mode: 0o700, flag: "wx" })
    await chmod(path, 0o700)
    await writeFile(ledger, "", { flag: "wx" })
    return [kind, { path: await realpath(path), sha256: new Bun.CryptoHasher("sha256").update(source).digest("hex"), reset_marker: marker, pid_ledger: await realpath(ledger) }]
  })))
  const manifest = { schema_version: 1, bun: { path: bun, sha256: new Bun.CryptoHasher("sha256").update(await Bun.file(bun).arrayBuffer()).digest("hex") }, fixtures }
  const serialized = JSON.stringify(manifest, null, 2) + "\n"
  await writeFile(join(directory, "manifest.json"), serialized, { flag: "wx" })
  process.stdout.write(serialized)
}
main().catch(() => { process.stderr.write("error: fixture generation failed\n"); process.exitCode = 1 })
