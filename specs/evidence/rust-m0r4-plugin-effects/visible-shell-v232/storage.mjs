import { createRequire } from "node:module"
import { writeFile } from "node:fs/promises"
import path from "node:path"
import { pathToFileURL } from "node:url"

const [checkout, stage, output] = process.argv.slice(2)
const app = path.join(checkout, "packages/app")
const stories = path.join(checkout, "packages/stories")
const { chromium } = createRequire(path.join(app, "package.json"))("@playwright/test")
const loader = createRequire(path.join(stories, "package.json"))
const { createServer } = await import(pathToFileURL(loader.resolve("vite")))
const server = await createServer({
  root: stories, configFile: path.join(stories, "vite.config.ts"), logLevel: "warn",
  resolve: { alias: [{ find: "@fixture/host", replacement: path.join(app, "component-tests/plugin-host.fixture.tsx") }] },
  server: { host: "127.0.0.1", port: 0, fs: { allow: [checkout, stage] } },
})
const report = { status: "failed", boots: [], pageErrors: [] }
let browser
try {
  await server.listen()
  browser = await chromium.launch({ executablePath: "/usr/bin/chromium", headless: true })
  const page = await browser.newPage()
  page.on("pageerror", error => report.pageErrors.push(error.message))
  const url = new URL("/@fs" + path.join(stage, "index.html"), server.resolvedUrls.local[0])
  for (const boot of ["A", "B", "C"]) {
    url.searchParams.set("boot", boot)
    await page.goto(url.href, { waitUntil: "domcontentloaded", timeout: 120000 })
    await page.waitForFunction(() => Boolean(window.__tgStorage), undefined, { timeout: 30000 })
    const state = await page.evaluate(() => window.__tgStorage)
    report.boots.push(state)
    if (state.boot !== boot || state.status !== "passed" || state.errors.length) throw Error("failed boot " + boot)
  }
  if (report.pageErrors.length) throw Error(report.pageErrors.join("\n"))
  report.status = "passed"
} catch (error) {
  report.failure = String(error)
} finally {
  await browser?.close()
  await writeFile(output, JSON.stringify(report))
  server.httpServer?.closeAllConnections()
  await Promise.race([server.close(), new Promise(resolve => setTimeout(resolve, 5000))])
}
process.exit(report.status === "passed" ? 0 : 1)
