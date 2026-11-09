import ts from "typescript"
import { rename, rm } from "node:fs/promises"
import { posix, resolve } from "node:path"
import { fileURLToPath } from "node:url"

const root = fileURLToPath(new URL("../../", import.meta.url))
const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const compare = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)
class Failure extends Error {}
const invalid = (): never => {
  throw new Failure("invalid baseline declaration")
}
function git(...args: string[]) {
  const result = Bun.spawnSync(["git", ...args], { cwd: root })
  if (result.exitCode !== 0) throw new Failure("required baseline Git data unavailable")
  return result.stdout.toString()
}
type Source = { path: string; line: number }
type Value = { value: string | null; resolution: "literal" | "dynamic" | "absent"; source: Source | null }
const consulted = new Map<string, { blob: string; file: ts.SourceFile }>()
function read(path: string) {
  const cached = consulted.get(path)
  if (cached) return cached.file
  const blob = git("rev-parse", `${commit}:${path}`).trim()
  const file = ts.createSourceFile(path, git("show", `${commit}:${path}`), ts.ScriptTarget.Latest, true)
  if ((file as ts.SourceFile & { parseDiagnostics: readonly ts.Diagnostic[] }).parseDiagnostics.length) invalid()
  consulted.set(path, { blob, file })
  return file
}
const source = (node: ts.Node): Source => ({
  path: node.getSourceFile().fileName,
  line: node.getSourceFile().getLineAndCharacterOfPosition(node.getStart()).line + 1,
})
const exported = (node: ts.Node) =>
  ts.canHaveModifiers(node) && ts.getModifiers(node)?.some((item) => item.kind === ts.SyntaxKind.ExportKeyword)
function declarations(file: ts.SourceFile) {
  return file.statements.flatMap((item) =>
    ts.isVariableStatement(item)
      ? item.declarationList.declarations.map((declaration) => ({ statement: item, declaration }))
      : [],
  )
}
function literal(node: ts.Expression, seen = new Set<string>()): string | undefined {
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) return node.text
  if (ts.isParenthesizedExpression(node) || ts.isAsExpression(node) || ts.isSatisfiesExpression(node))
    return literal(node.expression, seen)
  if (ts.isCallExpression(node) && node.expression.getText() === "ProviderID.make" && node.arguments.length === 1)
    return literal(node.arguments[0]!, seen)
  if (ts.isTemplateExpression(node)) {
    const values = node.templateSpans.map((span) => literal(span.expression, seen))
    if (values.some((value) => value === undefined)) return undefined
    return node.head.text + node.templateSpans.map((span, index) => values[index]! + span.literal.text).join("")
  }
  const file = node.getSourceFile()
  if (ts.isIdentifier(node)) {
    const key = `${file.fileName}:${node.text}`
    if (seen.has(key)) return undefined
    const next = new Set([...seen, key])
    const local = declarations(file).find((entry) => entry.declaration.name.getText() === node.text)
    if (local?.declaration.initializer) return literal(local.declaration.initializer, next)
    for (const item of file.statements) {
      if (
        !ts.isImportDeclaration(item) ||
        !ts.isStringLiteral(item.moduleSpecifier) ||
        !item.moduleSpecifier.text.startsWith(".")
      )
        continue
      const bindings = item.importClause?.namedBindings
      if (!bindings || !ts.isNamedImports(bindings)) continue
      const binding = bindings.elements.find((entry) => entry.name.text === node.text && !entry.isTypeOnly)
      if (!binding) continue
      const imported = read(
        posix.normalize(posix.join(posix.dirname(file.fileName), item.moduleSpecifier.text.replace(/\.js$/, ".ts"))),
      )
      const declaration = declarations(imported).find(
        (entry) =>
          exported(entry.statement) && entry.declaration.name.getText() === (binding.propertyName ?? binding.name).text,
      )
      return declaration?.declaration.initializer ? literal(declaration.declaration.initializer, next) : undefined
    }
  }
  if (
    ts.isPropertyAccessExpression(node) &&
    node.expression.getText() === "FalQueue" &&
    node.name.text === "DEFAULT_BASE_URL"
  ) {
    const declaration = declarations(read("packages/ai/src/protocols/utils/fal-queue.ts")).find(
      (entry) => entry.declaration.name.getText() === "DEFAULT_BASE_URL",
    )
    return declaration?.declaration.initializer ? literal(declaration.declaration.initializer, seen) : undefined
  }
  return undefined
}
function property(object: ts.ObjectLiteralExpression, name: string) {
  const item = object.properties.find((item) => item.name?.getText().replace(/^['"]|['"]$/g, "") === name)
  if (!item) return undefined
  if (ts.isPropertyAssignment(item)) return item.initializer
  if (ts.isShorthandPropertyAssignment(item)) return item.name
  return invalid()
}
function object(node: ts.Expression | undefined) {
  if (!node || !ts.isObjectLiteralExpression(node)) return invalid()
  return node
}
function findCall(node: ts.Node, predicate: (call: ts.CallExpression) => boolean): ts.CallExpression | undefined {
  if (ts.isCallExpression(node) && predicate(node)) return node
  return ts.forEachChild(node, (child) => findCall(child, predicate))
}
const unresolved: { owner_id: string; field: string; reason: "dynamic_declaration"; source: Source }[] = []
function value(owner: string, field: string, node?: ts.Expression, location?: ts.Node): Value {
  if (!node) return { value: null, resolution: "absent", source: null }
  const resolved = literal(node)
  const ref = source(location ?? node)
  if (resolved === undefined) unresolved.push({ owner_id: owner, field, reason: "dynamic_declaration", source: ref })
  return { value: resolved ?? null, resolution: resolved === undefined ? "dynamic" : "literal", source: ref }
}
function strings(node?: ts.Expression): string[] {
  if (!node) return []
  if (!ts.isArrayLiteralExpression(node)) return invalid()
  return node.elements.map((item) => {
    const result = ts.isExpression(item) ? literal(item) : undefined
    return result ?? invalid()
  })
}
function document() {
  const index = read("packages/ai/src/providers/index.ts")
  const providers = index.statements
    .map((item) => {
      if (
        !ts.isExportDeclaration(item) ||
        item.isTypeOnly ||
        !item.exportClause ||
        !ts.isNamespaceExport(item.exportClause) ||
        !item.moduleSpecifier ||
        !ts.isStringLiteral(item.moduleSpecifier)
      )
        return invalid()
      const namespace = item.exportClause.name.text
      const module = posix.join(posix.dirname(index.fileName), item.moduleSpecifier.text.replace(/\.js$/, ".ts"))
      const file = read(module)
      const names = file.statements.flatMap((entry) => {
        if (ts.isExportDeclaration(entry)) {
          if (entry.isTypeOnly) return []
          if (!entry.exportClause) return invalid()
          if (ts.isNamespaceExport(entry.exportClause)) return [entry.exportClause.name.text]
          return entry.exportClause.elements
            .filter((element) => !element.isTypeOnly)
            .map((element) => element.name.text)
        }
        if (!exported(entry)) return []
        if (ts.isVariableStatement(entry))
          return entry.declarationList.declarations.map((declaration) =>
            ts.isIdentifier(declaration.name) ? declaration.name.text : invalid(),
          )
        if (
          ts.isFunctionDeclaration(entry) ||
          ts.isClassDeclaration(entry) ||
          ts.isEnumDeclaration(entry) ||
          ts.isModuleDeclaration(entry)
        )
          return entry.name ? [entry.name.text] : invalid()
        return []
      })
      const id = declarations(file).find(
        (entry) => exported(entry.statement) && entry.declaration.name.getText() === "id",
      )
      return {
        id: `provider:${namespace}`,
        namespace,
        module,
        declared_id: value(`provider:${namespace}`, "declared_id", id?.declaration.initializer, id?.statement),
        exports: [...new Set(names)].sort(compare),
        source: source(item),
      }
    })
    .sort((a, b) => compare(a.id, b.id))
  if (providers.length !== 43) invalid()
  const paths = git("ls-tree", "-r", "--name-only", commit, "packages/ai/src/protocols")
    .trim()
    .split("\n")
    .filter((path) => /^packages\/ai\/src\/protocols\/[^/]+-(images|video|speech|transcription)\.ts$/.test(path))
  const media = paths
    .flatMap((path) => {
      const file = read(path)
      return declarations(file)
        .filter(
          (entry) => exported(entry.statement) && /^(protocol|upscaleProtocol)$/.test(entry.declaration.name.getText()),
        )
        .map((entry) => {
          const init = entry.declaration.initializer
          if (!init || !ts.isCallExpression(init)) return invalid()
          const own = object(init.arguments[0])
          const adapter = literal(property(own, "id") ?? invalid()) ?? invalid()
          const id = `media:${adapter}`
          const fal = init.expression.getText() === "FalQueue.protocol"
          const helper = fal ? read("packages/ai/src/protocols/utils/fal-queue.ts") : undefined
          const shared = helper
            ? (findCall(helper, (call) => call.expression.getText() === "MediaProtocol.queued") ?? invalid())
            : init
          const body = object(shared.arguments[0])
          const kind = shared.expression.getText().replace("MediaProtocol.", "")
          if (!["inline", "stream", "queued"].includes(kind)) return invalid()
          const model =
            declarations(file).find(
              (candidate) =>
                candidate.declaration.name.getText() ===
                (entry.declaration.name.getText() === "upscaleProtocol" ? "upscaleModel" : "model"),
            ) ?? invalid()
          const call =
            findCall(model.declaration, (candidate) => /\.fromRoute$/.test(candidate.expression.getText())) ?? invalid()
          const route = object(call.arguments[0])
          const provider = literal(property(route, "provider") ?? invalid()) ?? invalid()
          const stage = (name: string) => {
            const node = property(body, name)
            return node ? object(node) : undefined
          }
          const start = stage("start")
          const cancel = stage("cancel")
          const lifecycle =
            kind === "inline"
              ? ["body", "response"]
              : kind === "stream"
                ? ["body", "frames", "initial", "step", "finish"]
                : [
                    "start",
                    ...(start && property(start, "prepare") ? ["start.prepare"] : []),
                    "status",
                    "result",
                    ...(cancel ? ["cancel"] : []),
                  ]
          lifecycle
            .filter((name) => !name.includes("."))
            .forEach((name) => {
              if (!property(body, name)) invalid()
            })
          if (kind === "queued" && (!stage("status") || !stage("result"))) invalid()
          const method = cancel ? literal(property(cancel, "method") ?? invalid()) : null
          if (method !== null && !["POST", "PUT", "DELETE"].includes(method ?? "")) invalid()
          return {
            id,
            adapter_id: adapter,
            export_name: entry.declaration.name.getText(),
            modality:
              adapter.endsWith("images") || adapter === "stability-upscale" ? "image" : adapter.split("-").at(-1)!,
            kind,
            provider_id: provider,
            base_url: value(id, "base_url", property(route, "baseURL")),
            start_path: value(id, "start_path", property(route, "path") ?? invalid()),
            status_path: value(
              id,
              "status_path",
              kind === "queued" ? (property(stage("status")!, "path") ?? invalid()) : undefined,
            ),
            result_path: value(
              id,
              "result_path",
              kind === "queued" ? (property(stage("result")!, "path") ?? invalid()) : undefined,
            ),
            cancel_path: value(id, "cancel_path", cancel ? (property(cancel, "path") ?? invalid()) : undefined),
            lifecycle,
            cancel_method: method,
            unsupported: strings(property(own, "unsupported")),
            source: source(entry.statement),
            helper_sources: helper ? [source(shared)] : [],
          }
        })
    })
    .sort((a, b) => compare(a.id, b.id))
  if (media.length !== 23) invalid()
  return {
    schema_version: 1,
    baseline_commit: commit,
    providers,
    media,
    sources: [...consulted].map(([path, item]) => ({ path, blob: item.blob })).sort((a, b) => compare(a.path, b.path)),
    unresolved: unresolved.sort(
      (a, b) =>
        compare(a.owner_id, b.owner_id) ||
        compare(a.field, b.field) ||
        compare(a.source.path, b.source.path) ||
        a.source.line - b.source.line,
    ),
    limitations: [
      "provider_configuration_auth_and_model_selection_unqualified",
      "provider_wildcard_subpaths_not_enumerated",
      "llm_protocol_serialization_streaming_tools_usage_continuation_unqualified",
      "media_request_body_response_decoder_and_error_semantics_unqualified",
      "media_model_dependent_restrictions_unqualified",
      "media_stream_poll_resume_cancel_runtime_behavior_unqualified",
      "cli_commands_flags_aliases_defaults_choices_and_errors_next",
      "legacy_plugins_platforms_and_remaining_m0_obligations_open",
      "migration_current_owner_ai_core_plugin_target_owner_rust_ai_bun_sdk_adapter_stage_m5",
      "scenario_mapping_and_runtime_statuses_remain_open",
    ],
    declaration_enumeration_complete: true,
    behavior_qualified: false,
    full_m0_complete: false,
  }
}
async function main() {
  const options = new Map<string, string>()
  const args = Bun.argv.slice(2)
  for (let index = 0; index < args.length; index++) {
    const key = args[index]!
    if (!["--check", "--output"].includes(key) || options.has(key))
      throw new Failure("usage: generate-provider-media.ts [--check] [--output <path>]")
    const argument = key === "--output" ? args[++index] : "true"
    if (!argument || argument.startsWith("-"))
      throw new Failure("usage: generate-provider-media.ts [--check] [--output <path>]")
    options.set(key, argument)
  }
  const bytes = JSON.stringify(document(), null, 2) + "\n"
  const label = options.get("--output") ?? "rust/baseline.provider-media.json"
  const path = options.has("--output") ? resolve(label) : resolve(root, label)
  if (options.has("--check")) {
    const content = await Bun.file(path)
      .text()
      .catch((error: NodeJS.ErrnoException) => {
        throw new Failure(`${error.code === "ENOENT" ? "artifact missing" : "cannot read artifact"}: ${label}`)
      })
    if (content !== bytes) throw new Failure(`artifact differs: ${label}`)
    return
  }
  const temporary = `${path}.${crypto.randomUUID()}.tmp`
  try {
    await Bun.write(temporary, bytes, { createPath: false })
    await rename(temporary, path)
  } catch {
    await rm(temporary, { force: true }).catch(() => {})
    throw new Failure(`cannot write artifact: ${label}`)
  }
}
main().catch((error: unknown) => {
  const message = error instanceof Failure ? error.message : "invalid baseline declaration"
  process.stderr.write(`error: ${message}\n`)
  process.exitCode = message.startsWith("usage:") ? 2 : 1
})
