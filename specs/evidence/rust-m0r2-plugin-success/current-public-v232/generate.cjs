const fs = require('node:fs')
const path = require('node:path')
const cp = require('node:child_process')
const zlib = require('node:zlib')
const crypto = require('node:crypto')
const repo = cp.execFileSync('git', ['rev-parse', '--show-toplevel'], { encoding: 'utf8' }).trim()
const revision = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
const root = path.join(repo, 'rust/target/v2-base-upgrade')
if (cp.execFileSync('git', ['-C', root, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim() !== revision) throw Error('Pinned checkout revision mismatch')
const ts = require(path.join(repo, 'packages/plugin/node_modules/typescript'))
const pkg = path.join(root, 'packages/plugin')
const manifest = JSON.parse(cp.execFileSync('git', ['-C', root, 'show', `${revision}:packages/plugin/package.json`], { encoding: 'utf8' }))
const tracked = cp.execFileSync('git', ['-C', root, 'ls-tree', '-r', '--name-only', revision], { encoding: 'utf8' }).trim().split('\n')
const exportsMap = new Map()
for (const [key, target] of Object.entries(manifest.exports)) {
  if (!target || key.includes('*')) continue
  exportsMap.set(key, path.join(pkg, target))
}
for (const [key, target] of Object.entries(manifest.exports)) {
  if (!target || !key.includes('*')) continue
  const [prefix, suffix] = target.replace('./', 'packages/plugin/').split('*')
  for (const file of tracked.filter(x => x.startsWith(prefix) && x.endsWith(suffix))) {
    const name = key.replace('*', file.slice(prefix.length, file.length - suffix.length))
    const blocked = Object.entries(manifest.exports).some(([pattern, value]) => value === null && name.startsWith(pattern.split('*')[0]))
    if (!blocked && !exportsMap.has(name)) exportsMap.set(name, path.join(root, file))
  }
}
const config = ts.readConfigFile(path.join(pkg, 'tsconfig.json'), ts.sys.readFile)
const options = ts.parseJsonConfigFileContent(config.config, ts.sys, pkg).options
const originalHost = ts.createCompilerHost(options)
const pinned = new Set(tracked)
const host = { ...originalHost, readFile(file) {
  const relative = path.relative(root, file).split(path.sep).join('/')
  if (!pinned.has(relative)) return originalHost.readFile(file)
  return cp.execFileSync('git', ['-C', root, 'show', `${revision}:${relative}`], { encoding: 'utf8', maxBuffer: 20 * 1024 * 1024 })
} }
const program = ts.createProgram([...exportsMap.values()], options, host)
const checker = program.getTypeChecker()
const rows = []
const boundaries = []
const aliases = []
const references = []
const expanded = new Map()
const stock = tracked.filter(file => /(?:\/test\/|\/tests\/|\.test\.)/.test(file) && file.startsWith('packages/plugin/')).map(file => ({ file, lines: cp.execFileSync('git', ['-C', root, 'show', `${revision}:${file}`], { encoding: 'utf8' }).split('\n') }))
function anchor(node) {
  if (!node) return null
  const file = node.getSourceFile()
  return { file: path.relative(root, file.fileName).split(path.sep).join('/'), line: file.getLineAndCharacterOfPosition(node.getStart()).line + 1 }
}
function walk(type, id, direction, stack, depth, node) {
  const declarations = type.aliasSymbol?.declarations || type.symbol?.declarations || []
  const origin = anchor(declarations[0] || node)
  if (depth > 12 || stack.has(type)) { boundaries.push({ id, reason: depth > 12 ? 'depth-limit' : 'recursive-reference', origin }); return }
  if (origin && !(type.objectFlags & ts.ObjectFlags.Mapped) && (origin.file.includes('node_modules/') || origin.file.startsWith('..'))) { boundaries.push({ id, reason: 'external-dependency', origin }); return }
  if (expanded.has(type)) { references.push({ id, canonical: expanded.get(type), direction }); return }
  expanded.set(type, id)
  const next = new Set(stack).add(type)
  const signatures = type.getCallSignatures().concat(type.getConstructSignatures())
  signatures.forEach((signature, index) => {
    const declaration = signature.getDeclaration()
    const member = id.split('.').at(-1).replace(/\(.*|\|\d+/g, '')
    const candidates = member.length < 4 ? [] : stock.flatMap(file => file.lines.flatMap((line, lineIndex) => new RegExp(`\\b${member.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(line) ? [{ file: file.file, line: lineIndex + 1, status: 'lexical-candidate-not-runtime-evidence' }] : [])).slice(0, 8)
    rows.push({ id: `${id}#${index}`, member: id, direction, directionBasis: 'type-position-inference-requires-contract-review', signature: checker.signatureToString(signature, declaration, ts.TypeFormatFlags.NoTruncation), origin: anchor(declaration) || origin, evidence: 'pinned-source-contract', stockTestCandidates: candidates, runtime: 'unresolved-observable-claim' })
    signature.parameters.forEach(parameter => {
      const location = parameter.valueDeclaration || parameter.declarations?.[0] || declaration || node
      walk(checker.getTypeOfSymbolAtLocation(parameter, location), `${id}(${parameter.name})`, direction === 'plugin-to-host' ? 'host-to-plugin-callback' : 'plugin-to-host', next, depth + 1, location)
    })
    const result = checker.getReturnTypeOfSignature(signature)
    walk(result, `${id}()`, direction, next, depth + 1, declaration || node)
  })
  if (type.isUnionOrIntersection()) type.types.forEach((part, index) => walk(part, `${id}|${index}`, direction, next, depth + 1, node))
  if (type.flags & (ts.TypeFlags.StringLike | ts.TypeFlags.NumberLike | ts.TypeFlags.BooleanLike | ts.TypeFlags.Any | ts.TypeFlags.Unknown | ts.TypeFlags.Never | ts.TypeFlags.Void | ts.TypeFlags.Undefined | ts.TypeFlags.Null | ts.TypeFlags.TypeParameter)) return
  for (const property of type.getProperties()) {
    if (['prototype', 'caller', 'arguments', 'length', 'name', 'apply', 'call', 'bind', 'toString'].includes(property.name)) continue
    const location = property.valueDeclaration || property.declarations?.[0] || node
    if (!location) continue
    walk(checker.getTypeOfSymbolAtLocation(property, location), `${id}.${property.name}`, direction, next, depth + 1, location)
  }
}
for (const [subpath, file] of [...exportsMap].sort()) {
  const source = program.getSourceFile(file)
  if (!source) throw Error(`Missing public source ${file}`)
  const module = checker.getSymbolAtLocation(source)
  for (const symbol of checker.getExportsOfModule(module).sort((a, b) => a.name.localeCompare(b.name))) {
    const canonical = symbol.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(symbol) : symbol
    const node = canonical.valueDeclaration || canonical.declarations?.[0]
    if (!node) continue
    const id = `@opencode/plugin${subpath === '.' ? '' : subpath.slice(1)}:${symbol.name}`
    aliases.push({ id, canonical: anchor(node), symbol: canonical.name })
    const type = canonical.flags & ts.SymbolFlags.TypeAlias || canonical.flags & ts.SymbolFlags.Interface ? checker.getDeclaredTypeOfSymbol(canonical) : checker.getTypeOfSymbolAtLocation(canonical, node)
    walk(type, id, 'plugin-to-host', new Set(), 0, node)
  }
}
rows.sort((a, b) => a.id.localeCompare(b.id))
const contexts = []
const contextBoundaries = []
function contextWalk(type, id, stack, node, depth) {
  if (stack.has(type) || depth > 12) { contextBoundaries.push({ id, reason: 'recursive-or-depth-boundary' }); return }
  if (type.flags & (ts.TypeFlags.Any | ts.TypeFlags.Unknown)) { contextBoundaries.push({ id, reason: 'unresolved-type', type: checker.typeToString(type), origin: anchor(node) }); return }
  const signatures = type.getCallSignatures()
  if (signatures.length) {
    contexts.push({ id, signatures: signatures.map(signature => checker.signatureToString(signature, node, ts.TypeFormatFlags.NoTruncation)), origin: anchor(signatures[0].getDeclaration()) || anchor(node), direction: 'plugin-to-host', runtimeJoin: { status: 'unresolved', evidence: [] } })
  }
  const origin = anchor(type.symbol?.declarations?.[0])
  if (origin && !(type.objectFlags & ts.ObjectFlags.Mapped) && (origin.file.includes('node_modules/') || origin.file.startsWith('..'))) { contextBoundaries.push({ id, reason: 'external-dependency', origin }); return }
  if (!signatures.length && type.isUnionOrIntersection()) { type.types.forEach(part => contextWalk(part, id, new Set(stack).add(type), node, depth + 1)); return }
  if (!(type.flags & ts.TypeFlags.Object)) return
  for (const property of type.getProperties()) {
    if (depth === 0 && ['app', 'location', 'options', 'theme', 'themeMode', 'renderer'].includes(property.name)) continue
    const location = property.valueDeclaration || property.declarations?.[0] || node
    contextWalk(checker.getTypeOfSymbolAtLocation(property, location), `${id}.${property.name}`, new Set(stack).add(type), location, depth + 1)
  }
}
for (const [domain, relative] of Object.entries({ promise: 'promise/plugin.ts', effect: 'effect/plugin.ts', tui: 'tui/context.ts', gui: 'gui/context.ts' })) {
  const source = program.getSourceFile(path.join(pkg, 'src', relative))
  if (!source) throw Error(`Missing context source ${domain}`)
  const symbol = checker.getExportsOfModule(checker.getSymbolAtLocation(source)).find(symbol => symbol.name === 'Context')
  if (!symbol) throw Error(`Missing Context export ${domain}`)
  contextWalk(checker.getDeclaredTypeOfSymbol(symbol), domain, new Set(), symbol.declarations[0], 0)
}
contexts.sort((a, b) => a.id.localeCompare(b.id))
if (new Set(contexts.map(row => row.id)).size !== contexts.length) throw Error('Duplicate context method IDs')
const contextCounts = Object.fromEntries(['promise', 'effect', 'tui', 'gui'].map(domain => [domain, contexts.filter(row => row.id.startsWith(domain + '.')).length]))
const semanticChecks = ['promise.agent.list', 'effect.agent.list', 'tui.client.session.list', 'promise.credential.activate', 'promise.experimental.generate.text', 'promise.session.log', 'promise.rpc.call', 'effect.credential.activate', 'effect.experimental.generate.text', 'effect.session.log', 'effect.rpc.call'].map(id => ({ id, resolvedCallable: contexts.some(row => row.id === id), unresolvedBoundary: contextBoundaries.filter(row => id.startsWith(row.id)).map(row => row.id) }))
if (new Set(rows.map(x => x.id)).size !== rows.length || !rows.length) throw Error('Duplicate or missing selected IDs')
const domains = Object.fromEntries([...exportsMap.keys()].sort().map(key => [key, rows.filter(x => x.id.startsWith(`@opencode/plugin${key === '.' ? ':' : key.slice(1) + ':'}`)).length]))
const inventory = { revision, package: manifest.name, version: manifest.version, exports: [...exportsMap.keys()].sort(), contexts, contextCounts, contextBoundaries, semanticChecks, rows, aliases, references, boundaries: boundaries.sort((a, b) => a.id.localeCompare(b.id)), exclusions: ['null package export subpaths', 'external dependency internals', 'Function builtins', 'context app/location/options/theme/renderer metadata'], runtimeCredit: 0 }
const bytes = Buffer.from(JSON.stringify(inventory, null, 2) + '\n')
fs.writeFileSync(path.join(__dirname, 'inventory.json.gz'), zlib.gzipSync(bytes, { level: 9 }))
const summary = { revision, callableRows: rows.length, aliases: aliases.length, boundaries: boundaries.length, domains, contextCounts, contextBoundaries: contextBoundaries.length, semanticChecks, sha256: crypto.createHash('sha256').update(bytes).digest('hex'), runtimeCredit: 0 }
fs.writeFileSync(path.join(__dirname, 'summary.json'), JSON.stringify(summary, null, 2) + '\n')
console.log(JSON.stringify(summary))
