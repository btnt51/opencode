const fs = require("node:fs")
const path = require("node:path")
const crypto = require("node:crypto")
const { execFileSync } = require("node:child_process")

const root = path.resolve(__dirname, "../../..")
const checkout = path.join(root, "rust/target/v2-base-upgrade")
const ts = require(path.join(checkout, "node_modules/typescript"))
const filename = "packages/cli/src/commands/commands.ts"
const revisions = ["3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"]

function extract(revision) {
  const body = execFileSync("git", ["-C", checkout, "show", revision + ":" + filename], { encoding: "utf8" })
  const source = ts.createSourceFile(filename, body, ts.ScriptTarget.Latest, true)
  const rows = []
  function visit(node, parents) {
    if (!ts.isCallExpression(node) || node.expression.getText(source) !== "Spec.make") {
      ts.forEachChild(node, child => visit(child, parents))
      return
    }
    const [arg, options] = node.arguments
    if (!options || !ts.isObjectLiteralExpression(options)) throw new Error("Unrecognized CLI command options")
    const name = ts.isStringLiteral(arg) ? arg.text : parents.length === 0 && rows.length === 0 ? "opencode" : undefined
    if (name === undefined) throw new Error("Unrecognized CLI command name")
    const args = name === "opencode" ? [] : [...parents, name]
    const fields = Object.fromEntries(options.properties.filter(ts.isPropertyAssignment).map(p => [p.name.getText(source), p.initializer]))
    const aliases = fields.aliases?.elements.map(s => {
      if (!ts.isStringLiteral(s)) throw new Error("Dynamic CLI alias")
      return s.text
    }) ?? []
    const description = fields.description?.text
    if (!description) throw new Error("Missing command description for " + args.join(" "))
    const keys = fields.params && ts.isObjectLiteralExpression(fields.params)
      ? fields.params.properties.map(p => p.name?.getText(source) ?? p.getText(source))
      : fields.params ? [fields.params.getText(source)] : []
    const declarations = options.properties.filter(p => p.name?.getText(source) !== "commands").map(p => p.getText(source)).join("\n")
    const line = source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1
    const row = { args, aliases, description, keys, line, declarationSha256: crypto.createHash("sha256").update(declarations).digest("hex") }
    rows.push(row)
    if (fields.commands && !ts.isArrayLiteralExpression(fields.commands)) throw new Error("Dynamic CLI subcommands")
    for (const child of fields.commands?.elements ?? []) visit(child, args)
  }
  visit(source, [])
  const ids = rows.flatMap(r => [r.args, ...r.aliases.map(a => [...r.args.slice(0, -1), a])]).map(args => JSON.stringify(args))
  if (!rows.length || new Set(ids).size !== ids.length) throw new Error("Empty or duplicate CLI paths")
  return { revision, filename, sourceSha256: crypto.createHash("sha256").update(body).digest("hex"), rows }
}

const [historical, current] = revisions.map(extract)
const previous = new Map(historical.rows.map(r => [JSON.stringify(r.args), r]))
for (const command of current.rows) {
  const old = previous.get(JSON.stringify(command.args))
  command.previousDisposition = !old ? "new-path" : old.declarationSha256 === command.declarationSha256 ? "unchanged-declaration" : "changed-declaration"
}
const catalogPath = "specs/evidence/rust-m0r1-command-reconciliation/catalog1.json"
const catalog = JSON.parse(fs.readFileSync(path.join(root, catalogPath)))
for (const row of historical.rows) {
  const index = catalog.command_rows.findIndex(r => JSON.stringify(r.path) === JSON.stringify(row.args) && r.kind === "canonical")
  if (index < 0) throw new Error("Historical path outside accepted catalog: " + row.args.join(" "))
  row.catalog = { file: catalogPath, pointer: "/command_rows/" + index }
}
process.stdout.write(JSON.stringify({ historical, current }) + "\n")
