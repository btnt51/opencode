import { access, appendFile, chmod, mkdir, realpath, stat, writeFile } from "node:fs/promises"
import { constants } from "node:fs"
import { isAbsolute, join } from "node:path"

async function main() {
  const options = new Map<string, string>()
  const args = Bun.argv.slice(2)
  for (let index = 0; index < args.length; index++) {
    const key = args[index]
    if (!["--real-rust", "--output-dir"].includes(key) || options.has(key) || !args[index + 1] || !isAbsolute(args[index + 1])) throw new Error("required unique absolute --real-rust and --output-dir")
    options.set(key, args[++index])
  }
  if (options.size !== 2) throw new Error("required absolute --real-rust and --output-dir")
  const rust = await realpath(options.get("--real-rust")!)
  if (!(await stat(rust)).isFile()) throw new Error("real Rust executable unavailable")
  await access(rust, constants.R_OK | constants.X_OK)
  await mkdir(options.get("--output-dir")!, { recursive: true })
  const directory = await realpath(options.get("--output-dir")!)
  const fixtures = Object.fromEntries(await Promise.all((["operational", "cleanup"] as const).map(async (kind) => {
    const path = join(directory, `${kind}-wrapper`)
    const marker = join(directory, `${kind}.triggered`)
    const ledger = join(directory, `${kind}.pids.jsonl`)
    const source = `#!${process.execPath} --no-env-file
import { appendFileSync, closeSync, openSync, writeFileSync } from "node:fs"
const configuration = ${JSON.stringify({ kind, rust, marker, ledger })}
const token = crypto.randomUUID()
const record = (role, pid, phase, exit_code = null) => appendFileSync(configuration.ledger, JSON.stringify({ token, role, pid, phase, exit_code }) + "\\n")
record("wrapper", process.pid, "start")
process.on("exit", (code) => record("wrapper", process.pid, "exit", code))
const child = Bun.spawn([configuration.rust, ...Bun.argv.slice(2)], { cwd: process.cwd(), env: process.env, stdin: "pipe", stdout: "pipe", stderr: "pipe" })
record("child", child.pid, "start")
const requests = new Map()
let created = false
let cleanupFailure = false
let input = Buffer.alloc(0)
const parse = (line) => {
  try { return JSON.parse(line.toString("utf8")) } catch { return null }
}
const identify = (id) => JSON.stringify(id)
const persist = () => {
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
let forwarding = Promise.resolve()
process.stdin.on("data", (bytes) => {
  input = Buffer.concat([input, bytes])
  while (input.includes(10)) {
    const end = input.indexOf(10)
    const frame = parse(input.subarray(0, end))
    if (frame && (typeof frame.id === "string" || typeof frame.id === "number")) requests.set(identify(frame.id), frame.op)
    input = input.subarray(end + 1)
  }
  forwarding = forwarding.then(async () => { child.stdin.write(bytes); await child.stdin.flush() }).catch(() => {})
})
process.stdin.on("end", () => { forwarding = forwarding.then(() => child.stdin.end()).catch(() => {}) })
const output = async () => {
  const reader = child.stdout.getReader()
  let pending = Buffer.alloc(0)
  for (;;) {
    const chunk = await reader.read()
    if (chunk.done) break
    pending = Buffer.concat([pending, chunk.value])
    while (pending.includes(10)) {
      const end = pending.indexOf(10)
      const line = pending.subarray(0, end + 1)
      pending = pending.subarray(end + 1)
      const frame = parse(line)
      const operation = frame && requests.get(identify(frame.id))
      const successful = frame?.ok === true
      if (successful && operation === "session.create") created = true
      const stop = configuration.kind === "operational" && successful && operation === "session.enqueue" && persist()
      if (configuration.kind === "cleanup" && created && successful && operation === "close") { persist(); cleanupFailure = true }
      await write(process.stdout, line)
      if (frame && operation) requests.delete(identify(frame.id))
      if (stop) child.kill("SIGKILL")
    }
  }
  if (pending.length) await write(process.stdout, pending)
}
const errors = async () => {
  for await (const bytes of child.stderr) await write(process.stderr, bytes)
}
try {
  const [code] = await Promise.all([child.exited, output(), errors()])
  record("child", child.pid, "exit", code)
  process.stdin.destroy()
  await forwarding
  process.exit(cleanupFailure ? 1 : code)
} catch {
  child.kill("SIGKILL")
  const code = await child.exited
  record("child", child.pid, "exit", code)
  process.stdin.destroy()
  process.exit(1)
}
`
    await writeFile(path, source, { mode: 0o700 })
    await chmod(path, 0o700)
    await appendFile(ledger, "")
    return [kind, { path: await realpath(path), sha256: new Bun.CryptoHasher("sha256").update(source).digest("hex"), reset_marker: marker, pid_ledger: await realpath(ledger) }]
  })))
  const manifest = { schema_version: 1, real_rust: { path: rust, sha256: new Bun.CryptoHasher("sha256").update(await Bun.file(rust).arrayBuffer()).digest("hex") }, fixtures }
  const serialized = JSON.stringify(manifest, null, 2) + "\n"
  await writeFile(join(directory, "manifest.json"), serialized)
  process.stdout.write(serialized)
}
main().catch(() => {
  process.stderr.write("error: fixture generation failed\n")
  process.exitCode = 1
})
