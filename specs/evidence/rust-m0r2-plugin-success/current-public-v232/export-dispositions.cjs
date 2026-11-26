const fs = require('node:fs')
const path = require('node:path')
const cp = require('node:child_process')
const zlib = require('node:zlib')
const crypto = require('node:crypto')
const root = path.resolve(__dirname, '../../../..')
const ts = require(path.join(root, 'packages/plugin/node_modules/typescript'))
const revision = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
const inventory = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname, 'inventory.json.gz'))))
if (inventory.revision !== revision) throw Error('Release mismatch')
const cache = new Map()
function parsed(file) {
  if (cache.has(file)) return cache.get(file)
  const text = cp.execFileSync('git', ['-C', root, 'show', `${revision}:${file}`], { encoding: 'utf8' })
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true)
  const declarations = []
  function visit(node) {
    if (node.name && (ts.isIdentifier(node.name) || ts.isStringLiteral(node.name))) declarations.push(node)
    ts.forEachChild(node, visit)
  }
  visit(source)
  const value = { source, text, declarations }
  cache.set(file, value)
  return value
}
function receipt(relative, pointer, scope) {
  return { file: `specs/evidence/rust-m0r2-plugin-success/${relative}`, pointer, scope }
}
function json(relative) {
  const bytes = fs.readFileSync(path.join(__dirname, '..', relative))
  return JSON.parse(relative.endsWith('.gz') ? zlib.gunzipSync(bytes) : bytes)
}
const helper = json('gui-helpers-v232/run69.json.gz')
if (helper.status !== 'passed' || helper.exitCode || !helper.rootRemoved || helper.pageErrors.length || !helper.fixture.mounted || !helper.fixture.cleaned || helper.fixture.errors.length) throw Error('GUI helper run incomplete')
for (const [index, expected] of [[9, 'nested'], [10, 'outer-restored'], [11, 'outside-provider-threw']]) if (helper.fixture.observations[index]?.pluginContext !== expected) throw Error('TUI provider/hook observation missing')
const primitive = json('helper-public-v232/primitives61.json.gz')
const preset = json('helper-public-v232/preset61.json.gz')
for (const run of [primitive, preset]) if (run.status !== 'passed' || run.exitCode || !run.rootRemoved) throw Error('Stock helper run incomplete')
for (const run of [primitive, preset]) if (crypto.createHash('sha256').update(parsed(run.test).text).digest('hex') !== run.fixtureSHA256) throw Error('Stock helper source hash mismatch')
const helperSource = path.join(root, 'rust/e2e/tests/plugin-gui-helpers/suite.ts')
if (crypto.createHash('sha256').update(fs.readFileSync(helperSource)).digest('hex') !== helper.inputHashes[helperSource]) throw Error('GUI helper source hash mismatch')
const consumerEvidence = {
  'gui/core.ts:Registry.define': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/4', 'exact registry declaration'),
  'gui/core.ts:Contract.define': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/5', 'exact contract declaration'),
  'gui/core.ts:Ipc.define': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/6', 'exact IPC declaration and preserved spec'),
  'gui/core.ts:Store.global': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/7', 'global scope/schema/initial/from assertions'),
  'gui/core.ts:Store.session': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/7', 'session scope/schema/initial/from assertions'),
  'gui/plugin.ts:define': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/8', 'definition/setup identity'),
  'gui/solid.ts:usePanel': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/0', 'provided frame identity and reads; outside-provider rejection separately observed'),
  'gui/solid.ts:useDrawer': receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/1', 'provided drawer identity; outside-provider undefined separately observed'),
  'gui/solid.ts:usePlugin': receipt('current-gui-browser-v232/run34.json', '/returncode', 'component test plugin-host.spec.ts:1264 provider-bound context and rendered output'),
  'gui/solid.ts:bindPlugin': receipt('current-gui-browser-v232/run34.json', '/returncode', 'component test plugin-host.spec.ts:1264 provider-bound context and rendered output'),
  'gui/reactive.ts:createKeyed': receipt('helper-public-v232/primitives61.json.gz', '/tests', 'Live generation/value identity/equality tests'),
  'gui/reactive.ts:createLatest': receipt('helper-public-v232/primitives61.json.gz', '/tests', 'abort/stale reply/error clearing tests'),
  'gui/reactive.ts:createVisitState': receipt('helper-public-v232/primitives61.json.gz', '/tests', 'routing visit reset'),
  'gui/vite.ts:gui': receipt('helper-public-v232/preset61.json.gz', '/tests/0', 'actual CommonJS bundle build with provided modules'),
  'promise/plugin.ts:define': receipt('current-stock-v232/core-run.json', '/testResults/491', 'vcs-init.test.ts:22 direct Promise Plugin.define and initializer output'),
  'effect/plugin.ts:define': receipt('current-stock-v232/core-run.json', '/testResults/42', 'module.test.ts:196 actual host plugin definitions, transitive identity and callback output'),
  'tui/plugin.ts:define': receipt('tui-state-v232/runtime39/result.json', '/gates/0', 'loaded Plugin.define fixture with data/control/rendered assertions'),
  'tui/solid.ts:PluginContextProvider': { ...receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/9', 'actual public TUI provider: inner context identity, restored outer context identity and missing-provider behavior'), assertionPointers: ['/fixture/observations/9', '/fixture/observations/10', '/fixture/observations/11'], source: { file: 'rust/e2e/tests/plugin-gui-helpers/suite.ts', lines: [205, 214, 227] } },
  'tui/solid.ts:usePlugin': { ...receipt('gui-helpers-v232/run69.json.gz', '/fixture/observations/10', 'actual public TUI hook returns inner context, then restored outer context; throws with no provider'), assertionPointers: ['/fixture/observations/9', '/fixture/observations/10', '/fixture/observations/11'], source: { file: 'rust/e2e/tests/plugin-gui-helpers/suite.ts', lines: [210, 217, 227, 240] } },
}
const hostOwnership = {
  'host.ts': 'package entrypoint resolver/loader used by plugin hosts; plugin/test/host.test.ts fixtures',
  'runtime.ts': 'host runtime module installation and foreign package filtering; core/test/plugin/module.test.ts',
  'runtime-modules.ts': 'runtime module discovery/code construction used by host loader; core/test/plugin/module.test.ts:321+',
  'source.ts': 'source fingerprint/watch loader instantiated by core/src/plugin/module.ts:41',
  'source.bun.ts': 'source preparation selected by package #plugin-source Bun condition for source loader',
  'source.node.ts': 'source preparation selected by package #plugin-source Node condition for source loader',
  'source.package.ts': 'source loader package-target diagnostic, invoked by source preparation',
  'promise/adapter.ts': 'host adapter instantiated by core/src/plugin/module.ts:185 and paired real facade suites',
  'gui/host.ts': 'explicit header: host-internal renderer/main contract; plugins use IPC tokens instead',
  'gui/internal.ts': 'host Solid context plumbing reexported by gui/host, consumed by renderer host and public hook implementation',
  'gui/scope.ts': 'main-host instance lifetime; publicly reexported by gui/host; plugin/test/gui-scope.test.ts',
}
function runtimeMembers(node, source) {
  if (!node) return []
  if (ts.isFunctionDeclaration(node)) return [node.name.text]
  if (ts.isVariableDeclaration(node) && node.initializer) {
    if (ts.isArrowFunction(node.initializer) || ts.isFunctionExpression(node.initializer)) return [node.name.getText(source)]
    if (ts.isObjectLiteralExpression(node.initializer)) return node.initializer.properties.filter(property => ts.isMethodDeclaration(property) || ts.isPropertyAssignment(property) && (ts.isArrowFunction(property.initializer) || ts.isFunctionExpression(property.initializer))).map(property => `${node.name.getText(source)}.${property.name.getText(source)}`)
  }
  return []
}
const rows = inventory.aliases.map(alias => {
  const file = alias.canonical.file
  const input = parsed(file)
  const node = input.declarations.find(node => node.name.text === alias.symbol && input.source.getLineAndCharacterOfPosition(node.getStart()).line + 1 === alias.canonical.line)
  const relative = file.replace('packages/plugin/src/', '')
  const base = { id: alias.id, canonical: alias.canonical, declarationKind: node ? ts.SyntaxKind[node.kind] : 'SourceFileNamespace', runtimeEvidence: [] }
  if (['host', 'builtin', 'updater'].some(module => alias.id.startsWith(`@opencode/plugin/gui/${module}:`))) return { ...base, disposition: 'workspace-only-not-shipped', basis: 'script/pack.ts workspaceOnly explicitly nulls this export in the package; tsconfig.build.json excludes it. Workspace-manifest identity is retained without inventing a release consumer runtime requirement.', packagingProof: [{ file: 'packages/plugin/script/pack.ts', line: 7 }, { file: 'packages/plugin/tsconfig.build.json', line: 13 }], mandatoryRuntimeCase: false }
  if (!file.startsWith('packages/plugin/src/')) return { ...base, disposition: node && (ts.isInterfaceDeclaration(node) || ts.isTypeAliasDeclaration(node)) ? 'bounded-reexport-type-contract' : 'bounded-reexport-value-or-namespace', basis: 'Canonical declaration belongs to another pinned package; public identity retained, external Schema/Effect callable internals excluded from recursive plugin runtime denominator.', sourcePackage: file.split('/').slice(0, 2).join('/'), mandatoryRuntimeCase: false }
  if (node && (ts.isInterfaceDeclaration(node) || ts.isTypeAliasDeclaration(node))) return { ...base, disposition: 'type-contract', basis: 'Interface/type declaration has no emitted callable implementation. Context/editor/returned consumer methods are reconciled in their explicit denominators; host-invoked callbacks remain separately declared.', mandatoryRuntimeCase: false }
  if (!node) {
    const declarations = input.source.statements.flatMap(statement => ts.isFunctionDeclaration(statement) && statement.body && statement.modifiers?.some(modifier => modifier.kind === ts.SyntaxKind.ExportKeyword) ? [statement] : ts.isVariableStatement(statement) && statement.modifiers?.some(modifier => modifier.kind === ts.SyntaxKind.ExportKeyword) ? [...statement.declarationList.declarations] : [])
    const methods = [...new Set(declarations.flatMap(declaration => runtimeMembers(declaration, input.source)))].map(method => ({ method, evidence: consumerEvidence[`${relative}:${method}`] || null, status: consumerEvidence[`${relative}:${method}`] ? 'positive-scoped-witness' : 'unjoined', mandatoryRuntimeCase: !hostOwnership[relative] && !consumerEvidence[`${relative}:${method}`] }))
    return { ...base, disposition: 'namespace-reexport', basis: 'Export aliases a source module namespace. Emitted owned runtime member functions are listed explicitly; types are not counted as executions and same-declaration aliases do not multiply methods.', canonicalModule: file, runtimeOwnership: hostOwnership[relative] ? 'host-utility' : 'consumer-helper', methods, mandatoryRuntimeCase: methods.some(method => method.mandatoryRuntimeCase) }
  }
  const members = runtimeMembers(node, input.source)
  if (!members.length) return { ...base, disposition: 'declared-token-schema-or-data', initializer: ts.isVariableDeclaration(node) && node.initializer ? node.initializer.getText(input.source).slice(0, 180) : null, basis: 'Declaration emits data/token/schema value; no owned function implementation extracted. Typed callback signatures do not become runtime helper methods.', mandatoryRuntimeCase: false }
  if (hostOwnership[relative]) return { ...base, disposition: 'public-host-utility', methods: members, basis: hostOwnership[relative], mandatoryRuntimeCase: false, runtimeDisposition: 'scoped host evidence is reusable only where exact operation is linked; no blanket helper success' }
  if (relative === 'gui/builtin.ts') return { ...base, disposition: 'builtin-host-helper', methods: members, basis: 'gui/builtin declarations explicitly expose app builtin host members, older storage import homes and catalog loaders; not an additional third-party consumer Context root.', mandatoryRuntimeCase: false, runtimeDisposition: 'source contract; no blanket runtime success' }
  return { ...base, disposition: 'consumer-helper', methods: members.map(method => ({ method, evidence: consumerEvidence[`${relative}:${method}`] || null, status: consumerEvidence[`${relative}:${method}`] ? 'positive-scoped-witness' : 'unjoined', mandatoryRuntimeCase: !consumerEvidence[`${relative}:${method}`] })), basis: 'Owned exported function or function-valued object property, parsed from pinned declaration. Same declaration aliases share canonical implementation evidence.' }
}).sort((a, b) => a.id.localeCompare(b.id))
if (new Set(rows.map(row => row.id)).size !== rows.length || rows.length !== inventory.aliases.length) throw Error('Export identity reconciliation failed')
const mandatory = [...new Map(rows.flatMap(row => ['consumer-helper', 'namespace-reexport'].includes(row.disposition) ? row.methods.filter(method => method.mandatoryRuntimeCase).map(method => [`${row.canonical.file}:${method.method}`, { canonical: row.canonical, method: method.method, imports: rows.filter(other => other.canonical.file === row.canonical.file && other.canonical.line === row.canonical.line).map(other => other.id), closure: 'Invoke the actual exported helper in its valid owner/provider context; positively assert returned value/identity or rendered effect. Existing provider execution alone does not establish hook reads.' }]) : [])).values()]
const counts = Object.fromEntries([...new Set(rows.map(row => row.disposition))].sort().map(kind => [kind, rows.filter(row => row.disposition === kind).length]))
const output = { contract: 'GP1.1', revision, release: '2.3.2', historicalInventory: { release: '2.0.16', revision: '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a', qualification: 'specs/rust-m0r1-plugin-surface-qualification.json', disposition: 'frozen identity reference; not the current runtime denominator' }, exportCount: rows.length, counts, rows, mandatoryOutstanding: mandatory, otherDenominators: { directContexts: 'success-summary.json', editors: '../editor-public-v232/summary.json', mainContext: '../desktop-main-v232', callbacks: '../server-callbacks-v232', returnedControls: '../editor-public-v232/map.json.gz#/returnedControls' }, unchangedUserPluginEvidence: { root: 'specs/evidence/rust-epic1-v232-reference', scenarios: ['Direnv 0.1.2 owned shell marker', 'Magic Context 0.49.68 activation/ctx-status registration', 'AFT 0.66.0 status RPC'], scope: 'Exact fork/published runs retain distinct receipts; corroborate plugin loading and declared callback scenarios, never blanket exported helper coverage.' }, limitations: ['No external Schema/Effect type-internal recursion.', 'Export aliases and namespace reexports do not multiply execution counts.', 'Type callbacks are not callable helper implementations; consumer editors/returned controls have separate explicit scopes.', 'Host-only/builtin exported utilities retain source ownership dispositions and are not silently credited as consumer runtime successes.', 'GUI helpers run66 failed setup; run67 establishes the earlier GUI helper cases; run69 repeats them and adds actual TUI context provider/hook assertions.'] }
output.releaseExportCount = rows.filter(row => row.disposition !== 'workspace-only-not-shipped').length
output.workspaceManifestExportCount = rows.length
const consumerMethods = [...new Map(rows.filter(row => row.disposition === 'consumer-helper' || row.disposition === 'namespace-reexport' && row.runtimeOwnership === 'consumer-helper').flatMap(row => row.methods.map(method => [`${row.canonical.file}:${method.method}`, { source: row.canonical.file, method: method.method, status: method.status }]))).values()]
output.consumerMethodSummary = { canonicalMethods: consumerMethods.length, positiveScopedWitnesses: consumerMethods.filter(method => method.status === 'positive-scoped-witness').length, unjoined: consumerMethods.filter(method => method.status === 'unjoined').length, methods: consumerMethods }
output.releaseBoundary = { file: 'packages/plugin/script/pack.ts', line: 7, excludedExportSubpaths: ['./gui/host', './gui/builtin', './gui/updater'], note: '633 inventory aliases describe workspace-manifest exports. Shipped export count removes only explicit package workspaceOnly subpaths; canonical source aliases elsewhere remain.' }
output.unchangedUserPluginEvidence.receipts = ['direnv-runtime-attempt13/result.json', 'magic-context-runtime-attempt15/result.json', 'aft-runtime-attempt16/result.json', 'published-direnv-runtime-attempt17/result.json', 'published-magic-context-runtime-attempt17/result.json', 'published-aft-runtime-attempt17/result.json'].map(file => `specs/evidence/rust-epic1-v232-reference/${file}`)
output.declaredCallbackEvidence = { receipt: 'specs/evidence/rust-m0r2-plugin-success/server-callbacks-v232/runtime55/result.json#/gates/0', scope: 'paired actual callbacks preserve asserted mutations and stop after disposal; callback implementation roles remain separate from exported user-callable helpers' }
fs.writeFileSync(path.join(__dirname, 'export-dispositions.json'), JSON.stringify(output, null, 2) + '\n')
console.log(JSON.stringify({ exportCount: rows.length, counts, mandatoryOutstanding: mandatory }))
