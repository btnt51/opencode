import { createHash } from "node:crypto"
import { createReadStream } from "node:fs"
import { realpath } from "node:fs/promises"
import { join } from "node:path"
import { pathToFileURL } from "node:url"

const [mode, root] = process.argv.slice(2)
const clientPath = process.env.D06_CLIENT_SERVICE
const binaryHash = process.env.D06_BUNDLED_SHA256
if (!root || !clientPath || !binaryHash || (mode !== "info" && mode !== "stop")) process.exit(1)
const file = join(root, "state", "opencode", "service.json")
const record = join(root, "backend-live.json")

try {
  const { Service } = await import(pathToFileURL(clientPath).href)
  if (mode === "stop") {
    await Service.stop({ file, pty: "clear" })
    console.log(JSON.stringify({ stopped: true, registrationRemoved: !(await Bun.file(file).exists()) }))
  } else {
    const deadline = Date.now() + 46_000
    let info
    while (Date.now() < deadline) {
      const endpoint = await Service.discover({ file, version: "2.0.16" })
      if (endpoint?.auth?.type === "basic") {
        const url = new URL(endpoint.url)
        if (url.hostname === "0.0.0.0") url.hostname = "127.0.0.1"
        if (url.protocol !== "http:" || url.hostname !== "127.0.0.1" || !url.port) throw new Error("bad endpoint")
        try {
          const response = await fetch(url.origin + "/api/info", {
            headers: Service.headers(endpoint),
            redirect: "error",
            signal: AbortSignal.timeout(1600),
          })
          const payload = await response.json()
          if (response.status === 200 && payload?.version === "2.0.16" && Number.isSafeInteger(payload?.pid)) {
            info = { pid: payload.pid, version: payload.version, status: response.status, port: Number(url.port) }
            break
          }
        } catch {}
      }
      await Bun.sleep(150)
    }
    if (!info) throw new Error("owned backend is unavailable")
    const executable = await realpath("/proc/" + info.pid + "/exe")
    if (!executable.startsWith(root + "/")) throw new Error("backend executable is outside scope")
    const hash = createHash("sha256")
    for await (const chunk of createReadStream(executable)) hash.update(chunk)
    const actualHash = hash.digest("hex")
    const result = { status: info.status, version: info.version, pid: info.pid, bundledCLIMatches: actualHash === binaryHash }
    await Bun.write(record, JSON.stringify({ ...result, executable, executableSHA256: actualHash, port: info.port }))
    console.log(JSON.stringify(result))
  }
} catch {
  process.stderr.write("D06_OWNED_SERVICE_FAILED\n")
  process.exitCode = 1
}
