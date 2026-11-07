import { lstatSync, mkdirSync, readlinkSync, statSync, symlinkSync } from "node:fs"
import { dirname, isAbsolute, join, relative, resolve } from "node:path"
import { fileURLToPath } from "node:url"

function main() {
  const args = Bun.argv.slice(2)
  const seen = new Set<string>()
  let root = fileURLToPath(new URL("../../", import.meta.url))
  for (let i = 0; i < args.length; i++) {
    const arg = args[i]
    if ((arg !== "--check" && arg !== "--root") || seen.has(arg)) {
      console.error("bootstrap: invalid or duplicate argument")
      return 2
    }
    seen.add(arg)
    if (arg !== "--root") continue
    const value = args[++i]
    if (!value || !isAbsolute(value)) {
      console.error("bootstrap: --root requires an absolute path")
      return 2
    }
    root = resolve(value)
  }

  const links = [
    ["rust/e2e/fixtures/node_modules/effect", "packages/sdk/node_modules/effect"],
    ...["m1d", "m1e", "m1f"].map((name) => [
      `rust/e2e/fixtures/${name}/node_modules/@opencode-ai/plugin`,
      "rust/legacy-plugin",
    ]),
    ["rust/legacy-plugin/node_modules/zod", "packages/plugin/node_modules/zod"],
  ].map(([link, target]) => ({ link: join(root, link), target: join(root, target) }))

  // Validate the complete plan, including parent conflicts, before creating anything.
  const missing = links.filter(({ link, target }) => {
    if (!statSync(target, { throwIfNoEntry: false })?.isDirectory())
      throw new Error(`missing prerequisite directory: ${target}`)
    const entry = lstatSync(link, { throwIfNoEntry: false })
    if (entry) {
      if (entry.isSymbolicLink() && resolve(dirname(link), readlinkSync(link)) === target) return false
      throw new Error(`conflicting entry: ${link}`)
    }
    for (let parent = dirname(link); ; parent = dirname(parent)) {
      const entry = lstatSync(parent, { throwIfNoEntry: false })
      if (!entry) continue
      if (!statSync(parent, { throwIfNoEntry: false })?.isDirectory()) throw new Error(`conflicting parent: ${parent}`)
      break
    }
    return true
  })
  if (seen.has("--check") && missing.length) throw new Error(`missing link: ${missing[0].link}`)
  for (const entry of missing) {
    mkdirSync(dirname(entry.link), { recursive: true })
    symlinkSync(relative(dirname(entry.link), entry.target), entry.link, "dir")
  }
  console.log(JSON.stringify({ ok: true, changed: missing.length }))
  return 0
}

try {
  process.exitCode = main()
} catch (error) {
  console.error(`bootstrap: ${error instanceof Error ? error.message.split("\n")[0] : "failed"}`)
  process.exitCode = 1
}
