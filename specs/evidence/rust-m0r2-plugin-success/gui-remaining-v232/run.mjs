import { readFile, writeFile } from "node:fs/promises"
import { createRequire } from "node:module"
import path from "node:path"
import { pathToFileURL } from "node:url"

const [checkout, stage, result] = process.argv.slice(2)
const app = path.join(checkout, "packages/app")
const stories = path.join(checkout, "packages/stories")
const requireApp = createRequire(path.join(app, "package.json"))
const requireStories = createRequire(path.join(stories, "package.json"))
const { chromium } = requireApp("@playwright/test")
const { createServer } = await import(pathToFileURL(requireStories.resolve("vite")))
const host = path.join(app, "component-tests/plugin-host.fixture.tsx")

// Extend the stock test fixture at its platform and workspace-event inputs for this mount.
// Keep the module's original path so Vite resolves its application imports normally.
const server = await createServer({
  root: stories,
  configFile: path.join(stories, "vite.config.ts"),
  resolve: { alias: [{ find: "@fixture/host", replacement: host }] },
  plugins: [{
    name: "plugin-platform-fixture",
    enforce: "pre",
    async load(id) {
      if (id !== host) return
      const text = await readFile(host, "utf8")
      const start = text.indexOf("export function mountHostApis(")
      if (start < 0) throw Error("Missing stock mountHostApis fixture")
      let body = text.slice(start)
      for (const [before, after] of [
        ["definitions: readonly Entry[] }", "definitions: readonly Entry[]; platform?: Platform }"],
        ["<PlatformProvider value={web}>", "<PlatformProvider value={input.platform ?? web}>"],
        ["    writes,", "    writes,\n    workspaceRemoved: (value: { server: string; directory: string }) => captured.apis?.workspaceRemoved(value),"],
      ]) {
        if (body.split(before).length !== 2) throw Error("Stock fixture input does not match the pinned declaration")
        body = body.replace(before, after)
      }
      return text.slice(0, start) + body
    },
  }],
  server: { host: "127.0.0.1", port: 0, fs: { allow: [checkout, stage] } },
  logLevel: "warn",
})
const report = { status: "failed", pageErrors: [] }
let browser
try {
  await server.listen()
  browser = await chromium.launch({ headless: true, executablePath: "/usr/bin/chromium" })
  report.browser = browser.version()
  const page = await browser.newPage({ locale: "en" })
  page.on("pageerror", (error) => report.pageErrors.push(error.message))
  const url = new URL("/@fs" + path.join(stage, "index.html"), server.resolvedUrls.local[0])
  await page.goto(url.href, { waitUntil: "domcontentloaded", timeout: 120_000 })
  await page.waitForFunction(() => ["passed", "failed"].includes(window.__pluginGuiRemainingResult?.status), undefined, { timeout: 180_000 })
  report.fixture = await page.evaluate(() => window.__pluginGuiRemainingResult)
  if (report.fixture.status === "passed" && report.fixture.mounted && report.fixture.cleaned &&
      !report.fixture.errors.length && !report.pageErrors.length) report.status = "passed"
} catch (error) {
  report.failure = String(error)
} finally {
  await browser?.close()
  await server.close()
  await writeFile(result, JSON.stringify(report))
}
if (report.status !== "passed") process.exitCode = 1
