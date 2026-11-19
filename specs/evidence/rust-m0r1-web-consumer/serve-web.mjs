import path from "node:path"
import { pathToFileURL } from "node:url"

function option(name) {
  const index = process.argv.indexOf(name)
  const value = process.argv[index + 1]
  if (index < 0 || !value || value.startsWith("--")) throw new Error(`Missing ${name}`)
  return value
}

let server

try {
  const appRoot = path.resolve(option("--app-root"))
  const viteEntry = path.resolve(option("--vite-entry"))
  const cacheDir = path.resolve(option("--cache-dir"))
  const host = option("--host")
  const port = Number(option("--port"))
  if (host !== "127.0.0.1" || !Number.isInteger(port) || port < 0 || port > 65535) {
    throw new Error("Unsupported Vite bind address")
  }

  const { createServer, version } = await import(pathToFileURL(viteEntry).href)
  server = await createServer({
    configFile: path.join(appRoot, "vite.config.ts"),
    configLoader: "runner",
    root: appRoot,
    cacheDir,
    clearScreen: false,
    logLevel: "silent",
    server: { host, port, strictPort: true, allowedHosts: ["127.0.0.1"] },
  })
  await server.listen()

  const address = server.httpServer.address()
  if (!address || typeof address === "string") throw new Error("Vite has no TCP address")
  process.stdout.write(
    `WEB_VITE_READY ${JSON.stringify({ pid: process.pid, host, port: address.port, version })}\n`,
  )

  await new Promise((resolve) => {
    process.stdin.once("end", resolve)
    process.stdin.resume()
  })
  await server.close()
  server = undefined
} catch {
  process.stderr.write("WEB_VITE_STARTUP_OR_CLOSE_FAILED\n")
  process.exitCode = 1
} finally {
  if (server) await server.close().catch(() => {})
}
