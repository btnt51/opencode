import { chmodSync, lstatSync, mkdirSync, readFileSync, readdirSync, realpathSync, writeFileSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { cases, configs, definitions, hash, json, packageFiles, PIN, task } from "./schema"
import type { Fixture, GitOperation, Manifest, Repository } from "./schema"

const args = process.argv.slice(2)
if (args.length !== 2 || args[0] !== "--output" || !isAbsolute(args[1]!)) {
  process.stderr.write("usage: prepare.ts --output <absolute-directory>\n")
  process.exitCode = 2
} else {
  try { await prepare(args[1]!) } catch {
    process.stderr.write("fixture preparation failed\n")
    process.exitCode = 1
  }
}

async function prepare(output: string) {
  for (let path = resolve(output); ; path = dirname(path)) {
    if (lstatSync(path).isSymbolicLink()) throw new Error("symlink")
    if (dirname(path) === path) break
  }
  const metadata = lstatSync(output)
  if (!metadata.isDirectory() || metadata.uid !== process.getuid!() || (metadata.mode & 0o7777) !== 0o700 || readdirSync(output).length) throw new Error("output")
  const protectedPaths = [process.env.OPENCODE_M0L_BASELINE_ROOT, process.env.OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST, process.env.OPENCODE_M0R1_PLUGIN_PRESERVED_MANIFEST].filter((path): path is string => Boolean(path))
  if (protectedPaths.some((path) => realpathSync(output) === realpathSync(path) || realpathSync(output).startsWith(realpathSync(path) + "/"))) throw new Error("protected")
  const operations: GitOperation[] = []
  const fixtures: Fixture[] = []
  mkdirSync(join(output, "empty-git-template"), { mode: 0o700 })
  for (const id of cases) {
    const root = join(output, id)
    mkdirSync(root, { mode: 0o700 })
    const fixture: Fixture = { case_id: id, provenance: "owned_synthetic", files: [], repositories: [], packages: [], config_files: [...configs], marker_files: [], steps: [] }
    const write = (path: string, bytes: string) => {
      const destination = join(root, path.slice("/sandbox/".length))
      mkdirSync(dirname(destination), { recursive: true, mode: 0o700 })
      writeFileSync(destination, bytes, { mode: 0o600 })
    }
    const packageAt = (key: string, path: string, revision = "a") => {
      for (const [name, bytes] of Object.entries(packageFiles(key, revision))) write(path + "/" + name, bytes)
    }
    const git = async (key: string, argv: string[], before: string | null = null, after: string | null = null) => {
      const cwd = join(root, "git", key.toLowerCase())
      const started = performance.now()
      const command = ["-c", "core.hooksPath=" + join(output, "empty-git-template"), "-c", "init.templateDir=" + join(output, "empty-git-template"), ...argv]
      const child = Bun.spawn(["/usr/bin/git", ...command], { cwd, env: { PATH: "/usr/bin:/bin", HOME: process.env.HOME!, LANG: "C.UTF-8", LC_ALL: "C.UTF-8", GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null", GIT_AUTHOR_NAME: "Owned Fixture", GIT_AUTHOR_EMAIL: "fixture@invalid", GIT_COMMITTER_NAME: "Owned Fixture", GIT_COMMITTER_EMAIL: "fixture@invalid", GIT_AUTHOR_DATE: "2001-01-01T00:00:00Z", GIT_COMMITTER_DATE: "2001-01-01T00:00:00Z" }, stdin: "ignore", stdout: "pipe", stderr: "pipe" })
      const start = readFileSync(`/proc/${child.pid}/stat`, "utf8").split(") ").at(-1)!.split(" ")[19]!
      const [stdout, stderr, exit] = await Promise.all([new Response(child.stdout).arrayBuffer(), new Response(child.stderr).arrayBuffer(), child.exited])
      operations.push({ id: `${id}-G${String(operations.filter((op) => op.case_id === id).length + 1).padStart(2, "0")}`, case_id: id, phase: "prepare", namespace_id: null, kind: "git", argv: command, cwd, process_identity: { pid: child.pid, start_identity: start }, exit_code: exit, stdout_base64: Buffer.from(stdout).toString("base64"), stderr_base64: Buffer.from(stderr).toString("base64"), elapsed_ms: Math.max(0, Math.floor(performance.now() - started)), repository_key: key, before_revision: before, after_revision: after })
      if (exit !== 0) throw new Error("git")
      return Buffer.from(stdout).toString().trim()
    }
    const addPackage = async (key: string, seeded = false, moving = false, options: Record<string, string> = {}) => {
      const item = definitions[key]!
      const local = key === "J" || key === "TS"
      const repository = ["S", "T", "D", "N", "F"].includes(key)
      const path = local ? `/sandbox/fixtures/${key.toLowerCase()}` : `/sandbox/git/${key.toLowerCase()}`
      let repo: Repository | undefined
      if (repository) {
        packageAt(key, path)
        await git(key, ["init", "--initial-branch=main"])
        await git(key, ["add", "."])
        await git(key, ["commit", "-m", "fixture a"])
        const a = await git(key, ["rev-parse", "HEAD"])
        packageAt(key, path, "b")
        await git(key, ["add", "."])
        // T/N/F have no server revision marker; allow their genuine B object.
        await git(key, ["commit", "--allow-empty", "-m", "fixture b"])
        const b = await git(key, ["rev-parse", "HEAD"])
        await git(key, ["branch", "moving", a], null, a)
        await git(key, ["checkout", "--detach", a], b, a)
        repo = { key, source_path: join(root, "git", key.toLowerCase()), sandbox_path: path, revision_a: a, revision_b: b, initial_moving: a, files_a: Object.entries(packageFiles(key)).map(([path, bytes]) => ({ path, sha256: hash(bytes) })), files_b: Object.entries(packageFiles(key, "b")).map(([path, bytes]) => ({ path, sha256: hash(bytes) })) }
        fixture.repositories.push(repo)
      }
      if (local) packageAt(key, path)
      const target = repository ? `git+file://${path}#${moving ? "moving" : repo!.revision_a}` : local ? path : "fixture-seeded@1.0.0"
      const cache = `/sandbox/xdg/cache/opencode/npm/${repository ? `git-${key.toLowerCase()}-${hash(target).slice(0, 12)}` : target}/1`
      if (seeded) {
        packageAt(key, cache + "/node_modules/" + item.name)
        write(cache + "/package.json", json({ dependencies: { [item.name]: target } }))
        write(cache + "/package-lock.json", json({ lockfileVersion: 3, packages: { ["node_modules/" + item.name]: { version: "1.0.0", resolved: repository ? `git+file://${path}#${repo!.revision_a}` : target } } }))
      }
      fixture.packages.push({ key, ...item, target, preparation: seeded ? "seeded_installed" : "cold", repository_key: repository ? key : null, version: local ? "local" : repository ? repo!.revision_a : "1.0.0", revision: repo?.revision_a ?? null, options, server_path: local ? path + (key === "TS" ? "/server.ts" : "/server.js") : null, tui_directory: item.runtime === "tui" ? path : null })
      if (item.id) fixture.marker_files.push(`/sandbox/markers/${key.toLowerCase()}.json`)
      if (["tui", "dual"].includes(item.runtime)) fixture.marker_files.push(`/sandbox/markers/${key.toLowerCase()}-tui.json`)
      return target
    }
    const step = (...argv: string[]) => fixture.steps.push({ id: `${id}-${String(fixture.steps.length + 1).padStart(2, "0")}`, argv: ["plugin", ...argv], advance_before: null })
    const config = (plugins: unknown[], path = configs[0]!) => write(path, json({ plugins }))
    const removal = "fixture-remove@1.0.0"
    if (id === "P01") step()
    if (["A01", "A02", "A03", "A04", "E01", "A07"].includes(id)) {
      const key = ({ A01: "S", A02: "T", A03: "D", A04: "N", E01: "F", A07: "Q" } as Record<string, string>)[id]!
      const target = await addPackage(key, key === "Q")
      step("add", target)
      if (["A01", "A02"].includes(id)) step("add", target)
      if (id !== "A04") step("list")
      if (id === "E01") step("check", target)
    }
    if (id === "A05") for (const target of ["./local", "file:/sandbox/local", "https://example.invalid/plugin.tgz"]) step("add", target)
    if (id === "A06") step("add", "git+file:///sandbox/git/absent#moving")
    if (id.startsWith("C01-") || ["C02", "C03"].includes(id)) {
      const target = await addPackage("S", id === "C03", false, id === "C03" ? { tag: "kept" } : {})
      if (id.startsWith("C01-")) write(configs[Number(id.slice(-2)) - 1]!, "{\n  // retained\n  \"theme\": \"owned\"\n}\n")
      if (id === "C02") for (const path of configs.slice(0, 4)) write(path, "{\n  // retained\n  \"theme\": \"owned\"\n}\n")
      if (id === "C03") config([{ package: target, options: { tag: "kept" } }])
      step("add", target)
      if (id === "C03") step("list")
    }
    if (id.startsWith("C04-")) {
      const target = await addPackage("S")
      write(configs[0]!, ["{\n", "[]\n", "null\n", "{\"plugins\":{}}\n", "{\"plugins\":\"x\"}\n"][Number(id.slice(-2)) - 1]!)
      step("add", target)
    }
    if (id === "C05") { config([await addPackage("T", true)], configs[4]); step("list") }
    if (id.startsWith("R")) {
      if (["R02", "R03", "R05"].includes(id)) {
        if (id === "R05") write(configs[0]!, "{\n")
        else write(configs[0]!, `{// retained\n"plugins":["${removal}",{"package":"${removal}","options":{"kept":true}},"fixture-other@1.0.0"]}\n`)
      }
      if (["R02", "R04", "R05"].includes(id)) write(configs[4]!, `{// retained\n"plugins":["${removal}",{"package":"${removal}"},"fixture-other@1.0.0"]}\n`)
      step("remove", id === "R01" ? "fixture-absent@1.0.0" : removal)
      if (id === "R03") step("remove", removal)
    }
    if (["L01", "L04"].includes(id)) { step("list"); if (id === "L04") step("list", "--builtin") }
    if (["L02", "K01"].includes(id)) {
      const j = await addPackage("J", false, false, id === "L02" ? { tag: "js" } : {})
      config(id === "L02" ? [{ package: j, options: { tag: "js" } }, { package: await addPackage("TS", false, false, { tag: "ts" }), options: { tag: "ts" } }] : [j])
      if (id === "L02") step("list")
      else { step("check"); step("update") }
    }
    if (id === "L03") {
      packageAt("T", "/sandbox/config/plugins/owned-tui")
      write("/sandbox/cwd/.opencode/plugins/ignored.js", "export default {}\n")
      fixture.marker_files.push("/sandbox/markers/t-tui.json")
      fixture.packages.push({ key: "T", ...definitions.T!, target: "/sandbox/config/plugins/owned-tui", preparation: "cold", repository_key: null, version: "local", revision: null, options: {}, server_path: null, tui_directory: "/sandbox/config/plugins/owned-tui" })
      step("list")
    }
    if (id === "K02") {
      const s = await addPackage("S", true); const t = await addPackage("T", true)
      config([s]); config([t], configs[4]); step("check"); step("check", s); step("check", t); step("update")
    }
    if (["K03", "K04"].includes(id)) {
      const target = id === "K03" ? "fixture-uninstalled@latest" : "fixture-absent@1.0.0"
      if (id === "K03") {
        config([target], configs[4])
        fixture.packages.push({ key: "U", name: "fixture-uninstalled", id: null, runtime: "tui", target, preparation: "cold", repository_key: null, version: null, revision: null, options: {}, server_path: null, tui_directory: null })
      }
      step("check", target); step("update", target)
    }
    if (["U01", "U02"].includes(id)) {
      const target = await addPackage(id === "U01" ? "S" : "T", false, true)
      step("add", target); step("check", target); step("check", target)
      const repo = fixture.repositories[0]!
      fixture.steps[2]!.advance_before = { repository_key: repo.key, from: repo.revision_a, to: repo.revision_b }
      step("update", target); step("check", target); step("list")
    }
    const collect = (directory: string) => {
      for (const entry of readdirSync(directory, { withFileTypes: true })) {
        const path = join(directory, entry.name)
        if (entry.isDirectory()) collect(path)
        else if (entry.isFile()) fixture.files.push({ source_path: path, sandbox_path: "/sandbox/" + path.slice(root.length + 1), mode: lstatSync(path).mode & 0o7777, sha256: hash(readFileSync(path)), origin: "owned_synthetic" })
        else throw new Error("fixture kind")
      }
    }
    collect(root)
    fixture.files.sort((a, b) => a.sandbox_path.localeCompare(b.sandbox_path))
    fixture.marker_files.sort()
    fixtures.push(fixture)
  }
  const manifest: Manifest = { schema_version: 1, task, baseline_commit: PIN, fixtures, preparation_operations: operations }
  const bytes = json(manifest)
  writeFileSync(join(output, "manifest.json"), bytes, { flag: "wx", mode: 0o600 })
  chmodSync(join(output, "manifest.json"), 0o600)
  process.stdout.write(json({ fixture_manifest: { path: join(output, "manifest.json"), sha256: hash(bytes) } }))
}
