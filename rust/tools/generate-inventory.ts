import { rename, rm } from "node:fs/promises"
import { fileURLToPath } from "node:url"

// Reads only immutable Git blobs; no application modules or user configuration are loaded.
const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const artifact = new URL("../baseline.inventory.json", import.meta.url)
function git(...args: string[]) {
  const result = Bun.spawnSync(["git", ...args], { cwd: fileURLToPath(new URL("../../", import.meta.url)) })
  if (result.exitCode !== 0) throw new Error("required baseline Git data unavailable")
  return result.stdout.toString("utf8")
}
const read = (path: string) => git("show", `${commit}:${path}`)
const compare = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)
// Tokenization keeps strings atomic and discards comments so balanced calls cannot
// accidentally terminate at punctuation inside descriptions or commented examples.
type Token = { text: string; literal?: string; line: number }
function tokens(text: string): Token[] {
  const result: Token[] = []
  let i = 0
  let line = 1
  while (i < text.length) {
    const start = i
    const current = line
    if (/\s/.test(text[i])) {
      if (text[i++] === "\n") line++
      continue
    }
    if (text.slice(i, i + 2) === "//") {
      while (i < text.length && text[i] !== "\n") i++
      continue
    }
    if (text.slice(i, i + 2) === "/*") {
      i += 2
      while (i < text.length && text.slice(i, i + 2) !== "*/") {
        if (text[i++] === "\n") line++
      }
      if (i === text.length) throw new Error("unterminated comment")
      i += 2
      continue
    }
    if ("\"'`".includes(text[i])) {
      const quote = text[i++]
      while (i < text.length && text[i] !== quote) {
        if (text[i] === "\\") {
          i += 2
          continue
        }
        if (text[i++] === "\n") line++
      }
      if (i === text.length) throw new Error("unterminated string")
      i++
      const raw = text.slice(start, i)
      // Required literal declarations currently use JSON-compatible double quotes.
      result.push({ text: raw, literal: quote === '"' ? JSON.parse(raw) : undefined, line: current })
      continue
    }
    if (/[\w$]/.test(text[i])) {
      while (i < text.length && /[\w$]/.test(text[i])) i++
    } else i++
    result.push({ text: text.slice(start, i), line: current })
  }
  return result
}
function end(ts: Token[], start: number) {
  const stack: string[] = []
  const pairs: Record<string, string> = { "(": ")", "[": "]", "{": "}" }
  for (let i = start; i < ts.length; i++) {
    if (pairs[ts[i].text]) stack.push(pairs[ts[i].text])
    if ([")", "]", "}"].includes(ts[i].text)) {
      if (stack.pop() !== ts[i].text) throw new Error("unbalanced required syntax")
      if (!stack.length) return i
    }
  }
  throw new Error("unterminated required syntax")
}
function matches(ts: Token[], i: number, values: string[]) {
  return values.every((value, offset) => ts[i + offset]?.text === value)
}
try {
  if (Bun.argv.slice(2).some((arg) => arg !== "--check") || Bun.argv.length > 3)
    throw new Error("usage: generate-inventory.ts [--check]")
  const files = git("ls-tree", "-r", "--name-only", commit).trim().split("\n")
  const root = JSON.parse(read("package.json"))
  const globs: unknown = Array.isArray(root.workspaces) ? root.workspaces : root.workspaces?.packages
  if (!Array.isArray(globs) || !globs.every((value) => typeof value === "string"))
    throw new Error("invalid workspace declarations")
  const patterns = globs.map(
    (glob: string) =>
      new RegExp(
        "^" +
          glob
            .split("/")
            .map((part) => (part === "*" ? "[^/]+" : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))
            .join("/") +
          "/package\\.json$",
      ),
  )
  const packages = files
    .filter((path) => patterns.some((pattern) => pattern.test(path)))
    .sort(compare)
    .map((path) => {
      const pkg = JSON.parse(read(path))
      if (
        typeof pkg.name !== "string" ||
        (pkg.scripts !== undefined &&
          (typeof pkg.scripts !== "object" ||
            pkg.scripts === null ||
            Array.isArray(pkg.scripts) ||
            !Object.values(pkg.scripts).every((value) => typeof value === "string")))
      )
        throw new Error(`invalid manifest: ${path}`)
      return {
        path,
        name: pkg.name,
        scripts: Object.fromEntries(Object.entries(pkg.scripts ?? {}).sort(([a], [b]) => compare(a, b))),
        exports: pkg.exports ?? null,
      }
    })
  const endpoints: {
    method: string
    name: string
    path: string
    operation_id: string | null
    operation_identity: { id: string; origin: "explicit" | "group_endpoint"; group: string | null }
    source: { path: string; line: number }
  }[] = []
  const unresolved: { source: { path: string; line: number }; reason: string }[] = []
  const locationTokens = tokens(read("packages/protocol/src/groups/location.ts"))
  const locationIndex = locationTokens.findIndex((_, i) =>
    matches(locationTokens, i, ["const", "locationQueryOpenApi", "=", "OpenApi", ".", "annotations", "(", "{"]),
  )
  if (locationIndex < 0) throw new Error("missing location annotation")
  const locationAnnotation = locationTokens.slice(locationIndex + 3, end(locationTokens, locationIndex + 6))
  const groupFiles = files.filter((path) => path.startsWith("packages/protocol/src/groups/") && path.endsWith(".ts"))
  if (!groupFiles.length) throw new Error("missing HTTP groups")
  const openapi = JSON.parse(read("packages/protocol/openapi.json"))
  if (!read("bun.lock").includes('"effect@4.0.0-rc.112"')) throw new Error("unexpected pinned Effect version")
  for (const path of groupFiles) {
    const ts = tokens(read(path))
    // Resolve only unambiguous same-file string constants and simple templates.
    const constants = new Map<string, string>()
    for (let k = 0; k < ts.length; k++) {
      if (!matches(ts, k, ["const"]) || ts[k + 2]?.text !== "=" || ts[k + 3]?.literal === undefined) continue
      if (ts[k + 4]?.line === ts[k + 3].line && ts[k + 4]?.text !== ";") continue
      const name = ts[k + 1].text
      if (ts.filter((token, index) => token.text === name && ts[index - 1]?.text === "const").length !== 1) continue
      constants.set(name, ts[k + 3].literal!)
    }
    const groups: { start: number; finish: number; name: string }[] = []
    for (let k = 0; k < ts.length; k++) {
      if (!matches(ts, k, ["HttpApiGroup", ".", "make", "("]) || ts[k + 4]?.literal === undefined) continue
      let cursor = end(ts, k + 3) + 1
      while (ts[cursor]?.text === "." && ts[cursor + 2]?.text === "(") {
        const close = end(ts, cursor + 2)
        if (ts[cursor + 1].text === "add") groups.push({ start: cursor + 3, finish: close, name: ts[k + 4].literal! })
        cursor = close + 1
      }
    }
    for (let i = 0; i < ts.length; i++) {
      if (!matches(ts, i, ["HttpApiEndpoint", "."])) continue
      const source = { path, line: ts[i].line }
      if (
        !matches(ts, i + 3, ["("]) ||
        !["get", "post", "put", "patch", "del", "delete", "head", "options"].includes(ts[i + 2]?.text)
      ) {
        unresolved.push({ source, reason: "non_literal_endpoint" })
        continue
      }
      const finish = end(ts, i + 3)
      const name = ts[i + 4]?.literal
      const routeToken = ts[i + 6]
      const template = /^`\$\{([\w$]+)\}([^`$\\]*)`$/.exec(routeToken?.text ?? "")
      const route =
        routeToken?.literal ??
        constants.get(routeToken?.text) ??
        (template && constants.has(template[1]) ? constants.get(template[1])! + template[2] : undefined)
      if (
        name === undefined ||
        route === undefined ||
        ts[i + 5]?.text !== "," ||
        ![",", ")"].includes(ts[i + 7]?.text)
      ) {
        unresolved.push({ source, reason: "non_literal_endpoint" })
        continue
      }
      let cursor = finish + 1
      const ids: string[] = []
      let ambiguous = false
      while (ts[cursor]?.text === "." && ts[cursor + 2]?.text === "(") {
        const close = end(ts, cursor + 2)
        if (["annotate", "annotateMerge"].includes(ts[cursor + 1].text)) {
          const argument = ts.slice(cursor + 3, close)
          const annotation =
            argument.length === 1 && argument[0].text === "locationQueryOpenApi" ? locationAnnotation : argument
          if (!matches(annotation, 0, ["OpenApi", ".", "annotations", "(", "{"])) ambiguous = true
          else {
            const objectEnd = end(annotation, 4)
            for (let k = 5; k < objectEnd; k++) {
              if (["{", "[", "("].includes(annotation[k].text)) {
                k = end(annotation, k)
                continue
              }
              if (annotation[k].text !== "identifier" && annotation[k].literal !== "identifier") continue
              if (
                annotation[k + 1]?.text !== ":" ||
                annotation[k + 2]?.literal === undefined ||
                ![",", "}"].includes(annotation[k + 3]?.text)
              )
                ambiguous = true
              else ids.push(annotation[k + 2].literal!)
            }
          }
        }
        cursor = close + 1
      }
      if (ambiguous || ids.length > 1) {
        unresolved.push({ source, reason: "unresolved_operation_identifier" })
        continue
      }
      const group = groups.filter((group) => group.start <= i && i < group.finish)
      const identity = ids[0] ?? (group.length === 1 ? group[0].name + "." + name : undefined)
      const method = ts[i + 2].text === "del" ? "DELETE" : ts[i + 2].text.toUpperCase()
      // Fallback identities require both immutable group membership and the pinned OpenAPI tuple.
      if (
        !identity ||
        (!ids.length &&
          openapi.paths[route.replace(/:([\w]+)/g, "{$1}")]?.[method.toLowerCase()]?.operationId !== identity)
      ) {
        unresolved.push({ source, reason: "unresolved_operation_identifier" })
        continue
      }
      endpoints.push({
        method: ts[i + 2].text === "del" ? "DELETE" : ts[i + 2].text.toUpperCase(),
        name,
        path: route,
        operation_id: ids[0] ?? null,
        operation_identity: {
          id: identity,
          origin: ids.length ? "explicit" : "group_endpoint",
          group: ids.length ? null : group[0].name,
        },
        source,
      })
    }
  }
  endpoints.sort(
    (a, b) =>
      compare(a.path, b.path) ||
      compare(a.method, b.method) ||
      compare(a.name, b.name) ||
      compare(a.source.path, b.source.path) ||
      a.source.line - b.source.line,
  )
  unresolved.sort(
    (a, b) => compare(a.source.path, b.source.path) || a.source.line - b.source.line || compare(a.reason, b.reason),
  )
  const cliPath = "packages/cli/src/commands/commands.ts"
  const cliTokens = tokens(read(cliPath))
  const commands: string[] = []
  for (let i = 0; i < cliTokens.length; i++) {
    if (!matches(cliTokens, i, ["Spec", ".", "make", "("])) continue
    if (cliTokens[i + 4]?.literal === undefined) {
      if (matches(cliTokens, i - 3, ["const", "Root", "="])) continue
      throw new Error("nonliteral CLI declaration")
    }
    commands.push(cliTokens[i + 4].literal!)
  }
  const rootIndex = cliTokens.findIndex((_, i) => matches(cliTokens, i, ["const", "Root", "=", "Spec", ".", "make"]))
  if (rootIndex < 0 || !commands.length) throw new Error("missing CLI declarations")
  const build = tokens(read("packages/cli/script/build.ts"))
  const targetIndex = build.findIndex((_, i) => matches(build, i, ["const", "allTargets", ":"]))
  const assign = build.findIndex((token, i) => i > targetIndex && token.text === "=")
  if (targetIndex < 0 || build[assign + 1]?.text !== "[") throw new Error("missing release targets")
  const targetEnd = end(build, assign + 1)
  const release_targets: { os: string; arch: string; abi: string | null; avx2: false | null }[] = []
  for (let i = assign + 2; i < targetEnd; i++) {
    if (build[i].text === ",") continue
    if (build[i].text !== "{") throw new Error("invalid release target")
    const close = end(build, i)
    const values: Record<string, string | false> = {}
    for (let k = i + 1; k < close; k += 4) {
      const value = build[k + 2]
      if (
        build[k + 1]?.text !== ":" ||
        (value?.literal === undefined && value?.text !== "false") ||
        ![",", "}"].includes(build[k + 3]?.text)
      )
        throw new Error("invalid release target field")
      values[build[k].text] = value.literal ?? false
    }
    if (
      typeof values.os !== "string" ||
      typeof values.arch !== "string" ||
      (values.abi !== undefined && typeof values.abi !== "string") ||
      (values.avx2 !== undefined && values.avx2 !== false)
    )
      throw new Error("invalid release target values")
    release_targets.push({ os: values.os, arch: values.arch, abi: values.abi ?? null, avx2: values.avx2 ?? null })
    i = close
  }
  if (!release_targets.length) throw new Error("empty release targets")
  release_targets.sort(
    (a, b) =>
      compare(a.os, b.os) ||
      compare(a.arch, b.arch) ||
      compare(a.abi ?? "", b.abi ?? "") ||
      Number(a.avx2 === null) - Number(b.avx2 === null),
  )
  const evidencePaths = {
    session: [
      "packages/core/src/session.ts",
      "packages/core/src/session/inbox.ts",
      "packages/core/src/session/execution.ts",
      "packages/core/src/session/execution/restart.ts",
      "packages/core/src/session/instructions.ts",
      "packages/core/src/session/instruction-state.ts",
      "packages/core/src/session/instruction-entry.ts",
      "packages/core/src/instructions/index.ts",
    ],
    storage: [
      "packages/core/src/database/migration.ts",
      "packages/core/src/database/migration.gen.ts",
      "packages/core/src/database/schema.gen.ts",
      "packages/core/src/session/sql.ts",
    ],
    plugin: [
      "packages/plugin/package.json",
      "packages/plugin/src/promise/plugin.ts",
      "packages/plugin/src/effect/plugin.ts",
      "packages/plugin/src/host.ts",
      "packages/plugin/src/tui/index.ts",
      "packages/sdk/package.json",
    ],
    security: [
      "packages/core/src/sandbox.ts",
      "packages/core/src/sandbox/network.ts",
      "packages/core/src/notification.ts",
      "packages/core/src/plugin/command.ts",
      "packages/core/test/sandbox.test.ts",
      "packages/core/test/sandbox-network.test.ts",
      "packages/core/test/notification.test.ts",
      "packages/core/test/plugin/command.test.ts",
    ],
    checks: ["AGENTS.md", "README_RU.md", "package.json", "packages/core/script/test.ts"],
  }
  const evidence = Object.entries(evidencePaths)
    .sort(([a], [b]) => compare(a, b))
    .flatMap(([category, paths]) =>
      paths.sort(compare).map((path) => {
        read(path)
        const blob = git("rev-parse", `${commit}:${path}`).trim()
        if (!/^[a-f0-9]{40}$/.test(blob)) throw new Error("invalid evidence blob")
        return { category, path, blob }
      }),
    )
  if (typeof root.version !== "string" || typeof root.packageManager !== "string")
    throw new Error("invalid baseline manifest")
  const output =
    JSON.stringify(
      {
        schema_version: 1,
        baseline: { commit, version: root.version, package_manager: root.packageManager },
        packages,
        http: { kind: "declaration_inventory", endpoints, unresolved },
        cli: {
          commands: [...new Set(commands)].sort(compare),
          source: { path: cliPath, line: cliTokens[rootIndex].line },
        },
        release_targets,
        evidence,
        pending_m1: [
          "unchanged_promise_effect_plugins",
          "synchronous_transform_order_snapshots_reload",
          "registration_disposal_scope_cleanup",
          "callback_reentry",
          "aisdk_object_handles_stream_cancel",
          "host_failure_instance_lifetime",
          "legacy_opencode_ai_plugin_adapters",
        ],
      },
      null,
      2,
    ) + "\n"
  if (Bun.argv.includes("--check")) {
    if (!(await Bun.file(artifact).exists()) || (await Bun.file(artifact).text()) !== output)
      throw new Error("inventory differs from pinned baseline; regenerate it")
  } else {
    const temporary = new URL(`../.baseline.inventory.${crypto.randomUUID()}.tmp`, import.meta.url)
    try {
      await Bun.write(temporary, output)
      await rename(temporary, artifact)
    } finally {
      await rm(temporary, { force: true })
    }
  }
} catch (error) {
  console.error(`error: ${error instanceof Error ? error.message.split("\n")[0] : "inventory generation failed"}`)
  process.exitCode = 1
}
