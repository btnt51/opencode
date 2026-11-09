import ts from "typescript"
import { rename, rm } from "node:fs/promises"
import { isAbsolute, posix } from "node:path"
import { fileURLToPath } from "node:url"

const root = fileURLToPath(new URL("../../", import.meta.url))
const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
function git(...args: string[]) {
  const result = Bun.spawnSync(["git", ...args], { cwd: root })
  if (result.exitCode !== 0) throw new Error("required immutable baseline unavailable")
  return result.stdout.toString().trimEnd()
}
const compare = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)
class Usage extends Error {}
try {
  const args = Bun.argv.slice(2)
  const options = new Map<string, string>()
  for (let i = 0; i < args.length; i++) {
    const key = args[i]
    if (!["--stdout", "--check", "--output"].includes(key) || options.has(key)) throw new Usage("invalid options")
    const value = key === "--output" ? args[++i] : "true"
    if (!value || (key === "--output" && !isAbsolute(value))) throw new Usage("output must be absolute")
    options.set(key, value)
  }
  if (options.has("--stdout") && options.size > 1) throw new Usage("stdout conflicts with other options")
  const entries = git("ls-tree", "-r", commit)
    .split("\n")
    .map((line) => {
      const [metadata, path] = line.split("\t")
      return [path, metadata.split(" ")[2]] as const
    })
  const blobs = new Map(entries)
  const contents = new Map<string, string>()
  const read = (path: string) => {
    if (!blobs.has(path)) return undefined
    if (!contents.has(path)) contents.set(path, git("show", `${commit}:${path}`) + "\n")
    return contents.get(path)!
  }
  const virtual = "/__opencode_baseline__/"
  const workspace = new Map<string, { path: string; exports: Record<string, string> }>()
  for (const [path] of entries) {
    if (!/^packages\/[^/]+\/package.json$/.test(path)) continue
    const manifest = JSON.parse(read(path)!)
    workspace.set(manifest.name, { path: posix.dirname(path), exports: manifest.exports ?? {} })
  }
  const compilerOptions: ts.CompilerOptions = {
    target: ts.ScriptTarget.ESNext,
    module: ts.ModuleKind.ESNext,
    moduleResolution: ts.ModuleResolutionKind.Bundler,
    skipLibCheck: true,
    allowImportingTsExtensions: true,
    noEmit: true,
    strict: true,
    jsx: ts.JsxEmit.Preserve,
  }
  const host = ts.createCompilerHost(compilerOptions)
  const originalRead = host.readFile.bind(host)
  const originalExists = host.fileExists.bind(host)
  host.readFile = (path) =>
    path.startsWith(root + "packages/") && !/(^|\/)node_modules(\/|$)/.test(path.slice(root.length))
      ? read(path.slice(root.length))
      : path.startsWith(virtual)
        ? read(path.slice(virtual.length))
        : originalRead(path)
  host.realpath = (path) => {
    const resolved = ts.sys.realpath?.(path) ?? path
    return resolved.startsWith(root + "packages/") ? virtual + resolved.slice(root.length) : resolved
  }
  host.fileExists = (path) =>
    path.startsWith(root + "packages/") && !/(^|\/)node_modules(\/|$)/.test(path.slice(root.length))
      ? blobs.has(path.slice(root.length))
      : path.startsWith(virtual)
        ? blobs.has(path.slice(virtual.length))
        : originalExists(path)
  host.directoryExists = (path) => {
    const relative = path.startsWith(virtual)
      ? path.slice(virtual.length)
      : path.startsWith(root + "packages/") && !/(^|\/)node_modules(\/|$)/.test(path.slice(root.length))
        ? path.slice(root.length)
        : undefined
    return relative === undefined
      ? ts.sys.directoryExists(path)
      : entries.some(([name]) => name.startsWith(relative.replace(/\/$/, "") + "/"))
  }
  host.getSourceFile = (path, languageVersion) => {
    const text = host.readFile(path)
    return text === undefined ? undefined : ts.createSourceFile(path, text, languageVersion, true)
  }
  const resolve = (name: string, containing: string) => {
    const result = ts.resolveModuleName(name, containing, compilerOptions, host).resolvedModule
    return result ? { ...result, resolvedFileName: host.realpath!(result.resolvedFileName) } : undefined
  }
  host.resolveModuleNames = (names, containing) =>
    names.map((name) => {
      const pkgName = name.startsWith("@") ? name.split("/").slice(0, 2).join("/") : name.split("/")[0]
      const pkg = workspace.get(pkgName)
      if (pkg) {
        const key = name === pkgName ? "." : "." + name.slice(pkgName.length)
        const pattern = Object.keys(pkg.exports)
          .filter((pattern) => pattern.includes("*"))
          .sort((a, b) => b.length - a.length)
          .find((pattern) => {
            const [start, end] = pattern.split("*")
            return key.startsWith(start) && key.endsWith(end)
          })
        const exportPath =
          pkg.exports[key] ??
          (pattern
            ? pkg.exports[pattern].replace(
                "*",
                key.slice(pattern.indexOf("*"), key.length - pattern.split("*")[1].length),
              )
            : undefined)
        if (typeof exportPath === "string") return resolve(virtual + posix.join(pkg.path, exportPath), containing)
      }
      return resolve(
        name,
        containing.startsWith(virtual) && !name.startsWith(".") ? root + containing.slice(virtual.length) : containing,
      )
    })
  const roots = ["promise/plugin.ts", "effect/plugin.ts", "tui/context.ts"].map((path) => "packages/plugin/src/" + path)
  const program = ts.createProgram(
    roots.map((path) => virtual + path),
    compilerOptions,
    host,
  )
  if (program.getSourceFiles().some((file) => file.fileName.startsWith(root + "packages/")))
    throw new Error("baseline module resolution escaped immutable workspace")
  const checker = program.getTypeChecker()
  const failures = program
    .getSemanticDiagnostics()
    .filter((item) => [2307, 2694, 2305].includes(item.code) && item.file?.fileName.startsWith(virtual))
  if (failures.length) throw new Error(`baseline type resolution failed (${failures.length} diagnostics)`)
  type Feature = {
    id: string
    family: string
    path: string
    kind: string
    signatures: string[]
    type_refs: string[]
    source: { path: string; line: number; blob: string }
    owner: { current: string; target: string; stage: string }
  }
  const features: Feature[] = []
  const seen = new Set<string>()
  const typeSources = new Map<string, { path: string; line: number; blob: string }>()
  const extraction: {
    id: string
    owner: { current: string; target: string; stage: string }
    reason: string
    fields: string[]
  }[] = []
  const format = ts.TypeFormatFlags.NoTruncation | ts.TypeFormatFlags.UseAliasDefinedOutsideCurrentScope
  function walk(type: ts.Type, path: string, family: string, ancestors: Set<ts.Type>, depth = 0) {
    if (depth > 18 || ancestors.has(type)) {
      extraction.push({
        id: family + ":" + path,
        owner: { current: "typescript", target: "rust", stage: "M0B" },
        reason:
          depth > 18
            ? "Capability traversal depth exceeded"
            : "Recursive capability type retained without repeated expansion",
        fields: ["extraction"],
      })
      return
    }
    const chain = new Set([...ancestors, type])
    for (const symbol of checker.getPropertiesOfType(type).sort((a, b) => compare(a.name, b.name))) {
      const declaration = symbol.valueDeclaration ?? symbol.declarations?.[0]
      if (!declaration) continue
      const file = declaration.getSourceFile()
      if (!file.fileName.startsWith(virtual)) continue
      const member = checker.getTypeOfSymbolAtLocation(symbol, declaration)
      const memberPath = path + "." + symbol.name
      const id = family + ":" + memberPath
      if (seen.has(id)) continue
      seen.add(id)
      const calls = member.getCallSignatures()
      const sourcePath = file.fileName.slice(virtual.length)
      const typeDeclaration = (member.aliasSymbol ?? member.symbol)?.declarations?.[0]
      if (typeDeclaration?.getSourceFile().fileName.startsWith(virtual)) {
        const typeFile = typeDeclaration.getSourceFile()
        const typePath = typeFile.fileName.slice(virtual.length)
        typeSources.set(id, {
          path: typePath,
          line: typeFile.getLineAndCharacterOfPosition(typeDeclaration.getStart()).line + 1,
          blob: blobs.get(typePath)!,
        })
      }
      features.push({
        id,
        family,
        path: memberPath,
        kind: calls.length
          ? "callable"
          : typeDeclaration && !typeDeclaration.getSourceFile().fileName.startsWith(virtual)
            ? "opaque"
            : "property",
        signatures: calls.map((call) => checker.signatureToString(call, declaration, format)),
        type_refs: [checker.typeToString(member, declaration, format)],
        source: {
          path: sourcePath,
          line: file.getLineAndCharacterOfPosition(declaration.getStart()).line + 1,
          blob: blobs.get(sourcePath)!,
        },
        owner: { current: "typescript", target: "rust", stage: "M0B" },
      })
      // Only capability containers are traversed. Returned DTOs retain their type,
      // while callback inputs expose editor and registration surfaces explicitly.
      const declarations = member.aliasSymbol?.declarations ?? member.symbol?.declarations ?? []
      const owned = declarations.some((node) => /packages\/(plugin|client)\/src\//.test(node.getSourceFile().fileName))
      if (depth === 0 && ["app", "location", "options", "renderer", "theme", "themeMode"].includes(symbol.name))
        continue
      if (
        owned ||
        member.symbol?.name === "__type" ||
        checker
          .getPropertiesOfType(member)
          .some((property) =>
            property.declarations?.some((node) =>
              /packages\/(plugin|client)\/src\//.test(node.getSourceFile().fileName),
            ),
          )
      )
        walk(member, memberPath, family, chain, depth + 1)
      for (const call of calls) {
        const returned = checker.getReturnTypeOfSignature(call)
        const returnArguments =
          returned.aliasTypeArguments ??
          (returned.flags & ts.TypeFlags.Object && (returned as ts.ObjectType).objectFlags & ts.ObjectFlags.Reference
            ? checker.getTypeArguments(returned as ts.TypeReference)
            : [])
        const registration = [returned, ...returnArguments].find((value) =>
          /Registration$/.test(value.symbol?.name ?? ""),
        )
        if (registration) walk(registration, memberPath + ".return", family, chain, depth + 1)
        for (const parameter of call.parameters) {
          const at = parameter.valueDeclaration ?? parameter.declarations?.[0]
          if (!at) continue
          const parameterType = checker.getTypeOfSymbolAtLocation(parameter, at)
          for (const callback of parameterType.getCallSignatures()) {
            for (const input of callback.parameters) {
              const node = input.valueDeclaration ?? input.declarations?.[0]
              if (!node) continue
              const inputType = checker.getTypeOfSymbolAtLocation(input, node)
              if (/Editor$/.test((inputType.aliasSymbol ?? inputType.symbol)?.name ?? ""))
                walk(inputType, memberPath + ".callback." + input.name, family, chain, depth + 1)
            }
          }
        }
      }
    }
  }
  roots.forEach((path, index) => {
    const file = program.getSourceFile(virtual + path)!
    const symbol = checker
      .getExportsOfModule(checker.getSymbolAtLocation(file)!)
      .find((symbol) => symbol.name === "Context")
    if (!symbol) throw new Error("missing public Context")
    walk(checker.getDeclaredTypeOfSymbol(symbol), "Context", ["promise", "effect", "tui"][index], new Set())
  })
  features.sort((a, b) => compare(a.id, b.id))
  const inventoryText = await Bun.file(new URL("../baseline.inventory.json", import.meta.url)).text()
  if (
    new Bun.CryptoHasher("sha256").update(inventoryText).digest("hex") !==
    "a0fb9bef83d1ddcdd0f11fc6c75bc04c213b1f2074b1b3a64499cf6b267c4f7d"
  )
    throw new Error("immutable declaration inventory identity mismatch")
  const inventory = JSON.parse(inventoryText)
  if (inventory.baseline.commit !== commit) throw new Error("inventory baseline mismatch")
  const declaration = (family: string, path: string, signature: string, source: { path: string; line: number }) => {
    features.push({
      id: family + ":" + path,
      family,
      path,
      kind: "declaration",
      signatures: [signature],
      type_refs: [],
      source: { ...source, blob: blobs.get(source.path)! },
      owner: { current: "typescript", target: "rust", stage: "M0B" },
    })
  }
  // These six declarations retain the placeholder identities assigned before path resolution.
  const historicHttpLines: Record<string, number[]> = {
    "packages/protocol/src/groups/project.ts": [11, 22],
    "packages/protocol/src/groups/worktree.ts": [22, 36, 50, 64],
  }
  for (const endpoint of inventory.http.endpoints) {
    declaration(
      "http",
      endpoint.source.path +
        "#" +
        (historicHttpLines[endpoint.source.path]?.includes(endpoint.source.line)
          ? "line-" + endpoint.source.line
          : endpoint.name + " " + endpoint.method + " " + endpoint.path),
      JSON.stringify(endpoint),
      endpoint.source,
    )
  }
  for (const entry of inventory.http.unresolved) {
    const path = entry.source.path + "#line-" + entry.source.line
    declaration("http", path, entry.reason, entry.source)
    extraction.push({
      id: "http:" + path,
      owner: { current: "typescript", target: "rust", stage: "M0B" },
      reason: "HTTP declaration extraction unresolved: " + entry.reason,
      fields: ["extraction"],
    })
  }
  for (const command of inventory.cli.commands) declaration("cli", command, command, inventory.cli.source)
  for (const pkg of inventory.packages)
    declaration("package", pkg.name, JSON.stringify({ exports: pkg.exports, scripts: pkg.scripts }), {
      path: pkg.path,
      line: 1,
    })
  for (const platform of inventory.release_targets)
    declaration("platform", JSON.stringify(platform), JSON.stringify(platform), {
      path: "packages/cli/script/build.ts",
      line: 1,
    })
  features.sort((a, b) => compare(a.id, b.id))
  if (new Set(features.map((feature) => feature.id)).size !== features.length)
    throw new Error("duplicate feature identity")
  const normalized = features.map((feature) => ({
    id: feature.id,
    family: feature.family,
    path: ["promise", "effect", "tui"].includes(feature.family) ? feature.path.replace(/^Context\./, "") : feature.path,
    kind:
      feature.kind === "declaration"
        ? "declaration"
        : feature.kind === "opaque"
          ? "opaque"
          : feature.path.includes(".return.")
            ? "registration"
            : feature.path.includes(".callback.")
              ? "editor"
              : feature.kind === "callable"
                ? "method"
                : "value",
    signatures: feature.signatures,
    type_refs: feature.type_refs.map((name) => ({ name, source: typeSources.get(feature.id) ?? null })),
    source: feature.source,
    owner: feature.owner,
    scenario: {
      id: "unresolved:" + feature.id,
      description: "Public behavioral scenario awaits specification for " + feature.path,
      refs: [],
    },
    semantics: Object.fromEntries(
      ["side_effects", "errors", "ordering", "lifecycle"].map((field) => [
        field,
        {
          status: "unresolved",
          reason: "Declaration does not establish observable behavior; reviewed public scenario and evidence required",
          owner: "migration",
          stage: "M0B",
        },
      ]),
    ),
    qualification: ["baseline_ts", "rust_bridge"].map((target) => ({
      target,
      status: target === "baseline_ts" ? "planned" : "blocked",
      scenario: "unresolved:" + feature.id,
      refs: [],
      report: null,
      reason: "Missing reviewed public scenario and behavioral evidence",
    })),
  }))
  for (const family of ["promise", "effect", "tui"])
    extraction.push({
      id: family + ":Context." + (family === "tui" ? "client.rpc" : "rpc"),
      owner: { current: "typescript", target: "rust", stage: "M0B" },
      reason:
        "Returned RPC port method and event names depend on the caller definition; generic public types retained without inventing concrete names",
      fields: ["parameterized_return"],
    })
  const unresolved = normalized.flatMap((feature) =>
    ["scenario", "side_effects", "errors", "ordering", "lifecycle"].map((field) => ({
      feature_id: feature.id,
      field,
      reason: "Missing reviewed public scenario and semantic evidence",
      owner: "migration",
      stage: "M0B",
    })),
  )
  unresolved.push(
    ...extraction.flatMap((entry) =>
      entry.fields.map((field) => ({
        feature_id: entry.id,
        field,
        reason: entry.reason,
        owner: "migration",
        stage: "M0B",
      })),
    ),
  )
  unresolved.sort((a, b) => compare(a.feature_id, b.feature_id) || compare(a.field, b.field))
  const byFamily = Object.fromEntries(
    [...new Set(normalized.map((feature) => feature.family))]
      .sort(compare)
      .map((family) => [family, normalized.filter((feature) => feature.family === family).length]),
  )
  const byKind = Object.fromEntries(
    ["method", "value", "editor", "registration", "declaration", "opaque"].map((kind) => [
      kind,
      normalized.filter((feature) => feature.kind === kind).length,
    ]),
  )
  const output =
    JSON.stringify(
      {
        schema_version: 1,
        baseline: inventory.baseline,
        features: normalized,
        extraction: {
          typescript: ts.version,
          boundary:
            "Promise, Effect and TUI Context capabilities; callback editor inputs; Registration return lifecycle; external capabilities retain opaque declared types",
        },
        unresolved,
        summary: {
          features_total: normalized.length,
          by_family: byFamily,
          by_kind: byKind,
          qualification_counts: {
            baseline_ts: { planned: normalized.length, referenced_unrun: 0, qualified: 0, blocked: 0 },
            rust_bridge: { planned: 0, referenced_unrun: 0, qualified: 0, blocked: normalized.length },
          },
          unresolved_total: unresolved.length,
          enumeration_complete: false,
        },
      },
      null,
      2,
    ) + "\n"
  const destination = options.get("--output") ?? fileURLToPath(new URL("../baseline.behavior.json", import.meta.url))
  if (options.has("--stdout")) process.stdout.write(output)
  else if (options.has("--check")) {
    if (!(await Bun.file(destination).exists()) || (await Bun.file(destination).text()) !== output)
      throw new Error("behavior baseline differs or is missing")
  } else {
    const temporary = destination + "." + crypto.randomUUID() + ".tmp"
    try {
      await Bun.write(temporary, output)
      await rename(temporary, destination)
    } finally {
      await rm(temporary, { force: true })
    }
  }
} catch (error) {
  console.error(`error: ${error instanceof Error ? error.message.split("\n")[0] : "generation failed"}`)
  process.exitCode = error instanceof Usage ? 2 : 1
}
