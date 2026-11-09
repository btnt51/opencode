import ts from "typescript"
import { rename, rm, writeFile } from "node:fs/promises"
import { resolve } from "node:path"
import { fileURLToPath } from "node:url"

const root = fileURLToPath(new URL("../../", import.meta.url))
const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const paths = [
  "bun.lock",
  "package.json",
  "packages/cli/package.json",
  "packages/cli/src/commands/commands.ts",
  "packages/cli/src/framework/runtime.ts",
  "packages/cli/src/framework/spec.ts",
  "packages/cli/src/index.ts",
  "packages/cli/src/services/updater.ts",
  "packages/cli/src/version.ts",
]
const compare = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)
function fail(message: string): never {
  throw new Error(message)
}
function requireValue<T>(value: T | undefined): T {
  return value === undefined ? fail("invalid baseline declaration") : value
}
function git(...args: string[]) {
  const result = Bun.spawnSync(["git", ...args], { cwd: root })
  if (result.exitCode !== 0) fail("required baseline Git data unavailable")
  return result.stdout.toString()
}
function literal(node: ts.Node): string | number | boolean {
  if (ts.isStringLiteral(node)) return node.text
  if (ts.isNumericLiteral(node)) return Number(node.text.replaceAll("_", ""))
  if (node.kind === ts.SyntaxKind.FalseKeyword) return false
  if (node.kind === ts.SyntaxKind.TrueKeyword) return true
  return fail("invalid baseline declaration")
}
function string(node: ts.Node): string {
  const value = literal(node)
  return typeof value === "string" ? value : fail("invalid baseline declaration")
}
function object(node: ts.Node): ts.ObjectLiteralExpression {
  return ts.isObjectLiteralExpression(node) ? node : fail("invalid baseline declaration")
}
function array(node: ts.Node): ts.ArrayLiteralExpression {
  return ts.isArrayLiteralExpression(node) ? node : fail("invalid baseline declaration")
}
function fields(node: ts.Node) {
  return new Map(
    object(node).properties.map((item) => {
      if (!ts.isPropertyAssignment(item)) return fail("invalid baseline declaration")
      return [item.name.getText().replace(/^"|"$/g, ""), item.initializer] as const
    }),
  )
}
function declaration(texts: Map<string, string>) {
  const path = "packages/cli/src/commands/commands.ts"
  const file = ts.createSourceFile(path, requireValue(texts.get(path)), ts.ScriptTarget.Latest, true)
  const updater = ts.createSourceFile(
    "updater.ts",
    requireValue(texts.get("packages/cli/src/services/updater.ts")),
    ts.ScriptTarget.Latest,
    true,
  )
  const variables = new Map<string, ts.Expression>()
  function collect(node: ts.Node) {
    if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) && node.initializer)
      variables.set(node.name.text, node.initializer)
    ts.forEachChild(node, collect)
  }
  collect(file)
  const methods: string[] = []
  function findMethods(node: ts.Node) {
    if (ts.isVariableDeclaration(node) && node.name.getText(updater) === "methods" && node.initializer) {
      const value = ts.isAsExpression(node.initializer) ? node.initializer.expression : node.initializer
      methods.push(...array(value).elements.map(string))
    }
    ts.forEachChild(node, findMethods)
  }
  findMethods(updater)
  if (methods.length !== 7) fail("invalid baseline declaration")
  const source = (node: ts.Node) => ({ path, line: file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1 })
  function params(node: ts.Expression): { key: string; expression: ts.Expression }[] {
    if (ts.isIdentifier(node)) return params(requireValue(variables.get(node.text)))
    return object(node).properties.flatMap((item) => {
      if (ts.isSpreadAssignment(item)) return params(item.expression)
      if (!ts.isPropertyAssignment(item) || !ts.isIdentifier(item.name)) return fail("invalid baseline declaration")
      return [{ key: item.name.text, expression: item.initializer }]
    })
  }
  function parameter(owner: string, key: string, expression: ts.Expression) {
    if (
      !ts.isCallExpression(expression) ||
      !ts.isPropertyAccessExpression(expression.expression) ||
      expression.expression.name.text !== "pipe"
    )
      return fail("invalid baseline declaration")
    const constructor = expression.expression.expression
    if (!ts.isCallExpression(constructor) || !ts.isPropertyAccessExpression(constructor.expression))
      return fail("invalid baseline declaration")
    const namespace = constructor.expression.expression.getText(file)
    if (!["Flag", "Argument"].includes(namespace)) return fail("invalid baseline declaration")
    const type = constructor.expression.name.text
    if (!["boolean", "string", "integer", "choice", "keyValuePair"].includes(type))
      return fail("invalid baseline declaration")
    const result = {
      id: `${owner}:param:${key}`,
      key,
      kind: namespace === "Flag" ? "flag" : "argument",
      name: string(requireValue(constructor.arguments[0])),
      type,
      aliases: [] as string[],
      optional: false,
      default: { resolution: "absent", value: null as string | number | boolean | null },
      choices: [] as string[],
      hidden: false,
      cardinality: null as { modifier: string; min: number | null; max: number | null } | null,
      schema: null as string | null,
      transform: null as { resolution: string; error: string } | null,
      description: null as string | null,
      source: source(constructor),
    }
    if (type === "choice") {
      const choices = requireValue(constructor.arguments[1])
      result.choices = choices.getText(file) === "Updater.methods" ? methods : array(choices).elements.map(string)
    } else if (constructor.arguments.length !== 1) fail("invalid baseline declaration")
    for (const modifier of expression.arguments) {
      const call = ts.isCallExpression(modifier) ? modifier : undefined
      const access = call ? call.expression : modifier
      if (!ts.isPropertyAccessExpression(access) || access.expression.getText(file) !== namespace)
        fail("invalid baseline declaration")
      const name = access.name.text
      const arg = () => requireValue(call?.arguments[0])
      if (name === "optional" && !call) result.optional = true
      else if (name === "withHidden" && !call) result.hidden = true
      else if (name === "withAlias") result.aliases.push(string(arg()))
      else if (name === "withDescription") result.description = string(arg())
      else if (name === "withDefault") result.default = { resolution: "literal", value: literal(arg()) }
      else if (name === "withSchema") result.schema = arg().getText(file)
      else if (name === "atMost" || name === "atLeast") {
        const bound = literal(arg())
        if (typeof bound !== "number") fail("invalid baseline declaration")
        result.cardinality = {
          modifier: name,
          min: name === "atLeast" ? bound : null,
          max: name === "atMost" ? bound : null,
        }
      } else if (name === "variadic") {
        const bounds = fields(arg())
        const bound = (key: string) => {
          const value = bounds.get(key)
          if (!value) return null
          const number = literal(value)
          return typeof number === "number" ? number : fail("invalid baseline declaration")
        }
        result.cardinality = { modifier: name, min: bound("min"), max: bound("max") }
      } else if (name === "mapTryCatch" && call?.arguments.length === 2) {
        const error = call.arguments[1]
        if (!ts.isArrowFunction(error) || !ts.isStringLiteral(error.body)) fail("invalid baseline declaration")
        result.transform = { resolution: "dynamic", error: error.body.text }
      } else fail("invalid baseline declaration")
    }
    return result
  }
  type Command = {
    id: string
    path: string[]
    parent_id: string | null
    name: { resolution: string; value: string | null; fallback: string | null }
    aliases: string[]
    children: string[]
    description: string | null
    params: ReturnType<typeof parameter>[]
    source: ReturnType<typeof source>
  }
  const commands: Command[] = []
  function command(node: ts.Expression, parent: string[]): Command {
    if (!ts.isCallExpression(node) || node.expression.getText(file) !== "Spec.make" || node.arguments.length !== 2)
      return fail("invalid baseline declaration")
    const name = requireValue(node.arguments[0])
    const isRoot = commands.length === 0
    if (!isRoot && !ts.isStringLiteral(name)) fail("invalid baseline declaration")
    if (isRoot && name.getText(file) !== 'typeof OPENCODE_CLI_NAME === "string" ? OPENCODE_CLI_NAME : "opencode"')
      fail("invalid baseline declaration")
    const parts = isRoot ? [] : [...parent, string(name)]
    const id = parts.length ? `cli:${parts.join("/")}` : "cli:$"
    const properties = fields(requireValue(node.arguments[1]))
    if ([...properties.keys()].some((key) => !["description", "aliases", "params", "commands"].includes(key)))
      fail("invalid baseline declaration")
    const result = {
      id,
      path: parts,
      parent_id: isRoot ? null : parent.length ? `cli:${parent.join("/")}` : "cli:$",
      name: {
        resolution: isRoot ? "dynamic" : "literal",
        value: isRoot ? null : string(name),
        fallback: isRoot ? "opencode" : null,
      },
      aliases: properties.has("aliases") ? array(properties.get("aliases")!).elements.map(string) : [],
      children: [] as string[],
      description: properties.has("description") ? string(properties.get("description")!) : null,
      params: properties.has("params")
        ? params(properties.get("params")!).map((item) => parameter(id, item.key, item.expression))
        : [],
      source: source(node),
    }
    commands.push(result)
    if (properties.has("commands"))
      array(properties.get("commands")!).elements.forEach((child) => result.children.push(command(child, parts).id))
    return result
  }
  const rootCommand = command(requireValue(variables.get("Root")), [])
  const print = requireValue(variables.get("PrintLogs"))
  if (!ts.isCallExpression(print)) fail("invalid baseline declaration")
  const global = parameter("cli", "print-logs", requireValue(fields(requireValue(print.arguments[0])).get("flag")))
  global.id = "cli:global:print-logs"
  global.source = { path, line: 7 }
  const unresolved = [
    { owner_id: rootCommand.id, field: "name", reason: "dynamic_declaration", source: rootCommand.source },
    ...commands.flatMap((item) =>
      item.params
        .filter((param) => param.transform)
        .map((param) => ({
          owner_id: param.id,
          field: "transform",
          reason: "dynamic_declaration",
          source: param.source,
        })),
    ),
  ].sort((a, b) => compare(a.owner_id, b.owner_id) || compare(a.field, b.field))
  if (commands.length !== 45 || commands.flatMap((item) => item.params).length !== 121 || unresolved.length !== 2)
    fail("invalid baseline declaration")
  return { commands: commands.sort((a, b) => compare(a.id, b.id)), globals: [global], unresolved }
}

try {
  const args = Bun.argv.slice(2)
  let check = false
  let label = "rust/baseline.cli.json"
  const seen = new Set<string>()
  for (let i = 0; i < args.length; i++) {
    const option = args[i]!
    if (seen.has(option) || !["--check", "--output"].includes(option))
      fail("usage: generate-cli.ts [--check] [--output <path>]")
    seen.add(option)
    if (option === "--check") check = true
    if (option === "--output") {
      const value = args[++i]
      if (!value || value.startsWith("-")) fail("usage: generate-cli.ts [--check] [--output <path>]")
      label = value
    }
  }
  const sources = paths.map((path) => ({ path, blob: git("rev-parse", `${commit}:${path}`).trim() }))
  const texts = new Map(paths.map((path) => [path, git("show", `${commit}:${path}`)]))
  const extracted = (() => {
    try {
      return declaration(texts)
    } catch {
      return fail("invalid baseline declaration")
    }
  })()
  const document = {
    schema_version: "m0k/1",
    baseline_commit: commit,
    commands: extracted.commands,
    globals: extracted.globals,
    runtime_inputs: [
      "root_name_build_override",
      "version_build_value_or_local",
      "channel_build_value_or_local",
      "artifact_build_value_or_cli",
    ],
    sources,
    unresolved: extracted.unresolved,
    limitations: [
      "framework_generated_options_and_parser_error_rendering_unqualified",
      "local_option_inheritance_and_boolean_negation_unqualified",
      "handler_defaults_environment_config_and_runtime_errors_unqualified",
      "pair_url_transform_runtime_behavior_unqualified",
      "cli_runtime_help_and_argument_validation_corpus_required_next",
      "legacy_platform_and_remaining_m0_obligations_open",
      "full_m0_m2_m3_remain_open",
    ],
    declaration_enumeration_complete: true,
    behavior_qualified: false,
    full_m0_complete: false,
  }
  const bytes = JSON.stringify(document, null, 2) + "\n"
  const destination = seen.has("--output") ? resolve(label) : resolve(root, label)
  if (check) {
    let existing: string
    try {
      existing = await Bun.file(destination).text()
    } catch (error) {
      const code = (error as NodeJS.ErrnoException).code
      fail(`${code === "ENOENT" ? "artifact missing" : "cannot read artifact"}: ${label}`)
    }
    if (existing !== bytes) fail(`artifact differs: ${label}`)
  } else {
    const temporary = `${destination}.${process.pid}.${crypto.randomUUID()}.tmp`
    try {
      await writeFile(temporary, bytes, { flag: "wx" })
      await rename(temporary, destination)
    } catch {
      fail(`cannot write artifact: ${label}`)
    } finally {
      await rm(temporary, { force: true }).catch(() => {})
    }
  }
} catch (error) {
  const message = error instanceof Error ? error.message : "invalid baseline declaration"
  const usage = message.startsWith("usage:")
  process.stderr.write(`error: ${message}\n`)
  process.exitCode = usage ? 2 : 1
}
