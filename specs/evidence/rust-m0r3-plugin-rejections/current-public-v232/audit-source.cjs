const fs = require('node:fs')
const path = require('node:path')
const cp = require('node:child_process')
const zlib = require('node:zlib')
const crypto = require('node:crypto')
const root = path.resolve(__dirname, '../../../..')
const pinned = path.join(root, 'rust/target/v2-base-upgrade')
const ts = require(path.join(root, 'packages/plugin/node_modules/typescript'))
const revision = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
const files = new Map()
function read(file) {
  if (files.has(file)) return files.get(file)
  const text = cp.execFileSync('git', ['-C', root, 'show', `${revision}:${file}`], { encoding: 'utf8', maxBuffer: 20 * 1024 * 1024 })
  const item = { file, text, source: ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true), declarations: [] }
  function visit(node) {
    if ((ts.isVariableDeclaration(node) || ts.isFunctionDeclaration(node) || ts.isImportSpecifier(node) || ts.isBindingElement(node) || ts.isParameter(node)) && node.name && ts.isIdentifier(node.name)) item.declarations.push(node)
    ts.forEachChild(node, visit)
  }
  visit(item.source)
  files.set(file, item)
  return item
}
const core = 'packages/core/src/plugin/host.ts'
const promise = 'packages/plugin/src/promise/adapter.ts'
const tui = 'packages/tui/src/plugin/api.tsx'
const gui = 'packages/app/src/runtime/plugin/host.tsx'
const apis = 'packages/app/src/runtime/plugin/host-apis.tsx'
const main = 'packages/desktop/src/main/plugin/host.ts'
const initial = [core,promise,tui,gui,apis,main,'packages/app/src/runtime/plugin/ui.tsx','packages/tui/src/context/data.tsx','packages/client/src/solid/data.ts','packages/tui/src/context/keymap.tsx','packages/tui/src/context/storage.tsx','packages/tui/src/context/attention.tsx','packages/tui/src/context/session-tabs.tsx','packages/tui/src/context/panel.tsx','packages/tui/src/context/local.tsx','packages/desktop/src/main/plugin/storage.ts']
initial.forEach(read)
const options = { noResolve: true, noLib: true, target: ts.ScriptTarget.ESNext, module: ts.ModuleKind.ESNext, jsx: ts.JsxEmit.Preserve }
const host = ts.createCompilerHost(options)
host.getSourceFile = (filename) => {
  const file = path.relative(pinned, filename).split(path.sep).join('/')
  return files.get(file)?.source
}
const program = ts.createProgram(initial.map(file => path.join(pinned,file)), options, host)
const checker = program.getTypeChecker()
const relative = filename => filename.startsWith(pinned + path.sep) ? path.relative(pinned,filename).split(path.sep).join('/') : filename
const itemOf = node => files.get(relative(node.getSourceFile().fileName))
const loc = node => {
  const source = node.getSourceFile()
  return { file: relative(source.fileName), line: source.getLineAndCharacterOfPosition(node.getStart()).line + 1, endLine: source.getLineAndCharacterOfPosition(node.end).line + 1, revision }
}
function unwrap(node) {
  while (node && (ts.isParenthesizedExpression(node) || ts.isAsExpression(node) || ts.isSatisfiesExpression(node) || ts.isNonNullExpression(node))) node = node.expression
  return node
}
function scope(node) {
  for (let at = node.parent; at; at = at.parent) if (ts.isFunctionLike(at) || ts.isSourceFile(at)) return at
}
function declaration(identifier) {
  const declarations = checker.getSymbolAtLocation(identifier)?.declarations || []
  const found = declarations.find(node => ts.isFunctionDeclaration(node) && node.body) || declarations.find(node => ts.isVariableDeclaration(node) || ts.isFunctionDeclaration(node) || ts.isImportSpecifier(node) || ts.isBindingElement(node) || ts.isParameter(node))
  if (found) return found
  const item = itemOf(identifier)
  if (!item) return
  return item.declarations.filter(node => node.name.text === identifier.text && scope(node)?.pos <= identifier.pos && scope(node)?.end >= identifier.end).sort((a,b) => (scope(a).end - scope(a).pos) - (scope(b).end - scope(b).pos))[0]
}
function moduleFile(specifier, owner) {
  owner = relative(owner)
  if (specifier.startsWith('.')) {
    const base = path.posix.normalize(path.posix.join(path.posix.dirname(owner),specifier)).replace(/\.js$/, '')
    return [base+'.ts',base+'.tsx',base+'/index.ts',base+'/index.tsx'].find(file => tracked.has(file))
  }
  const match = specifier.match(/^@opencode\/([^/]+)(?:\/(.*))?$/)
  if (!match) return
  const packageFile = `packages/${match[1]}/package.json`
  if (!tracked.has(packageFile)) return
  const manifest = JSON.parse(read(packageFile).text)
  const key = match[2] ? './'+match[2] : '.'
  const entries = Object.entries(manifest.exports || {})
  const exact = entries.find(([pattern]) => pattern === key)
  const target = exact?.[1] ?? entries.filter(([pattern]) => pattern.includes('*')).sort((a,b) => b[0].length-a[0].length).flatMap(([pattern,target]) => {
    const [before,after] = pattern.split('*')
    return key.startsWith(before) && key.endsWith(after) && typeof target === 'string' ? [target.replace('*',key.slice(before.length,key.length-after.length))] : []
  })[0]
  return typeof target === 'string' ? path.posix.normalize(`packages/${match[1]}/${target}`) : undefined
}
const tracked = new Set(cp.execFileSync('git',['-C',root,'ls-tree','-r','--name-only',revision],{encoding:'utf8'}).trim().split('\n'))
function imported(node) {
  const decl = ts.isImportSpecifier(node) ? node : declaration(node)
  if (!decl || !ts.isImportSpecifier(decl)) return
  const statement = decl.parent.parent.parent
  const target = moduleFile(statement.moduleSpecifier.text,decl.getSourceFile().fileName)
  if (!target) return
  const name = decl.propertyName?.text || decl.name.text
  return exported(target,name)
}
function exported(file,name,seen=new Set()) {
  const key = file+':'+name
  if (seen.has(key)) return
  seen.add(key)
  const item = read(file)
  const direct = item.declarations.find(node => node.name.text === name && (ts.isFunctionDeclaration(node) || ts.isVariableDeclaration(node)))
  if (direct) return direct
  for (const statement of item.source.statements) {
    if (!ts.isExportDeclaration(statement) || !statement.moduleSpecifier) continue
    const target = moduleFile(statement.moduleSpecifier.text,file)
    if (!target) continue
    if (statement.exportClause && ts.isNamespaceExport(statement.exportClause) && statement.exportClause.name.text === name) return { module:target }
    if (!statement.exportClause) {
      const found = exported(target,name,seen)
      if (found) return found
    }
    if (statement.exportClause && ts.isNamedExports(statement.exportClause)) for (const element of statement.exportClause.elements) if (element.name.text === name) return exported(target,element.propertyName?.text || name,seen)
  }
}
function identifier(file,name) {
  return read(file).declarations.find(node => node.name.text === name && (ts.isVariableDeclaration(node) || ts.isFunctionDeclaration(node)))
}
function assigned(file,name) {
  let found
  function visit(node) {
    if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.EqualsToken && ts.isIdentifier(node.left) && node.left.text === name && ts.isObjectLiteralExpression(unwrap(node.right))) found = node.right
    ts.forEachChild(node,visit)
  }
  visit(read(file).source)
  return found
}
function returns(node) {
  if (ts.isArrowFunction(node) && !ts.isBlock(node.body)) return [node.body]
  const result = []
  function visit(at) {
    if (at !== node && ts.isFunctionLike(at)) return
    if (ts.isReturnStatement(at) && at.expression) result.push(at.expression)
    ts.forEachChild(at,visit)
  }
  visit(node)
  return result
}
function objects(input,seen=new Set(),bindings=new Map()) {
  const node = unwrap(input)
  if (!node || seen.has(node) || seen.size > 35) return []
  const next = new Set(seen).add(node)
  if (ts.isObjectLiteralExpression(node)) return [node]
  if (ts.isVariableDeclaration(node)) return objects(node.initializer,next,bindings)
  if (ts.isIdentifier(node)) return bindings.has(node.text) ? objects(bindings.get(node.text),next,bindings) : objects(declaration(node),next,bindings)
  if (ts.isFunctionLike(node)) return returns(node).flatMap(value => objects(value,next,bindings))
  if (ts.isConditionalExpression(node)) return [...objects(node.whenTrue,next,bindings),...objects(node.whenFalse,next,bindings)]
  if (ts.isBinaryExpression(node)) return objects(node.right,next,bindings)
  if (ts.isPropertyAccessExpression(node)) return fields(node.expression,[node.name.text],next,bindings).flatMap(value => objects(value,next,bindings))
  if (ts.isCallExpression(node)) {
    if (node.expression.getText()==='Object.assign') return node.arguments.flatMap(argument=>objects(argument,next,bindings))
    let callee = unwrap(node.expression)
    if (ts.isIdentifier(callee)) {
      const decl = declaration(callee)
      callee = decl && ts.isImportSpecifier(decl) ? imported(decl) : decl
    } else if (ts.isPropertyAccessExpression(callee)) callee = fields(callee.expression,[callee.name.text],next,bindings)[0]
    if (callee && ts.isVariableDeclaration(callee)) callee = unwrap(callee.initializer)
    if (callee && ts.isPropertyAssignment(callee)) callee = unwrap(callee.initializer)
    if (callee && ts.isFunctionLike(callee)) {
      const args = new Map(bindings)
      callee.parameters.forEach((parameter,index) => { if (ts.isIdentifier(parameter.name) && node.arguments[index]) args.set(parameter.name.text,node.arguments[index]) })
      return objects(callee,next,args)
    }
  }
  return []
}
function fields(root,parts,seen=new Set(),bindings=new Map()) {
  if (!parts.length) return [root]
  return objects(root,seen,bindings).flatMap(object => object.properties.filter(property => property.name?.getText(object.getSourceFile()).replace(/^['"]|['"]$/g,'') === parts[0]).flatMap(property => {
    const value = ts.isPropertyAssignment(property) ? property.initializer : ts.isShorthandPropertyAssignment(property) ? declaration(property.name) : property
    return parts.length === 1 ? [value || property] : fields(value,parts.slice(1),new Set(seen),bindings)
  }))
}
function initProvider(file) {
  let found
  function visit(node) {
    if (ts.isPropertyAssignment(node) && node.name.getText()==='init' && ts.isArrowFunction(unwrap(node.initializer))) found = node.initializer
    ts.forEachChild(node,visit)
  }
  visit(read(file).source)
  return found
}
function namedFunction(file,name) { return identifier(file,name) }
const roots = {
  effect:identifier(core,'context'), promise:identifier(promise,'context2'), tui:assigned(tui,'context'), gui:identifier(gui,'context'),
  'gui-factory':identifier(gui,'factories'), 'gui-api':identifier(apis,'apis'), 'gui.ui':identifier('packages/app/src/runtime/plugin/ui.tsx','ui'),
  'gui-attached':identifier(apis,'mounted'), main:identifier(main,'context'),
  'tui.data':identifier('packages/client/src/solid/data.ts','result'), 'tui-data-override':initProvider('packages/tui/src/context/data.tsx'),
  'tui.keymap':namedFunction('packages/tui/src/context/keymap.tsx','useState'),
  'tui.keymap.mode':namedFunction('packages/tui/src/context/keymap.tsx','createMode'),
  'tui.attention':namedFunction('packages/tui/src/attention.ts','createTuiAttention'),
  'tui.storage':identifier('packages/tui/src/context/storage.tsx','storage'),
}
const serviceCache = new Map()
function serviceRoot(file) {
  if (serviceCache.has(file)) return serviceCache.get(file)
  const item = read(file)
  const candidates = []
  function visit(node) {
    if (ts.isCallExpression(node) && node.expression.getText(item.source)==='Service.of' && node.arguments[0]) candidates.push(node.arguments[0])
    if (ts.isVariableDeclaration(node) && node.type?.getText(item.source)==='Interface' && ts.isObjectLiteralExpression(unwrap(node.initializer))) candidates.push(node.initializer)
    ts.forEachChild(node,visit)
  }
  visit(item.source)
  const result = candidates.sort((a,b) => (objects(b)[0]?.properties.length||0)-(objects(a)[0]?.properties.length||0))[0]
  serviceCache.set(file,result)
  return result
}
function serviceTarget(identifierNode,members) {
  const decl = declaration(identifierNode)
  const init = decl && ts.isVariableDeclaration(decl) ? unwrap(decl.initializer) : undefined
  const value = init && ts.isYieldExpression(init) ? unwrap(init.expression) : undefined
  if (!value || !ts.isPropertyAccessExpression(value) || value.name.text!=='Service' || !ts.isIdentifier(value.expression)) return
  const owner = imported(value.expression)
  if (!owner?.module) return
  const root = serviceRoot(owner.module)
  const target = root && fields(root,members)[0]
  return target ? { owner:owner.module,member:members.join('.'),node:target } : undefined
}
function facts(node,depth=0) {
  if (!node || !node.kind) return
  const exposedAt = loc(node)
  if (ts.isIdentifier(node)) node = declaration(node) || node
  if (ts.isVariableDeclaration(node)) node = node.initializer || node
  if (ts.isFunctionDeclaration(node) && !node.body && node.name) node = itemOf(node).declarations.find(value=>ts.isFunctionDeclaration(value)&&value.body&&value.name?.text===node.name.text) || node
  const location = loc(node)
  const text = node.getText(node.getSourceFile())
  const guards = []
  const delegates = []
  const localCalls = []
  const calls = []
  const normalReturns = []
  function visit(at) {
    if (ts.isThrowStatement(at)) guards.push({ ...loc(at),kind:'throw',expression:at.expression.getText().slice(0,320) })
    if (ts.isReturnStatement(at) && (!at.expression || /^(?:false|undefined|null|\[\]|\{\})$/.test(at.expression.getText()))) normalReturns.push({...loc(at),expression:at.expression?.getText() || 'undefined',scope:'normal return in its lexical branch; not a universal non-rejection proof'})
    if (ts.isCallExpression(at)) {
      calls.push({...loc(at),receiver:at.expression.getText(),scope:'call site only; no failure inferred from name'})
      const expression = at.expression.getText()
      if (/^(?:Promise\.reject|Effect\.(?:fail|die)|Schema\.decodeUnknown)/.test(expression)) guards.push({ ...loc(at),kind:'reject-fail-or-schema-boundary',expression:expression.slice(0,240) })
      if (ts.isIdentifier(at.expression)) {
        const target = declaration(at.expression)
        if (target && (ts.isFunctionDeclaration(target) || ts.isVariableDeclaration(target)) && target !== node && target.getStart() !== node.getStart()) localCalls.push({ name:at.expression.text,source:loc(target),expression:target.getText().slice(0,450) })
      }
    }
    if (ts.isPropertyAccessExpression(at) && !(ts.isPropertyAccessExpression(at.parent) && at.parent.expression===at)) {
      const members = []
      let receiver = at
      while (ts.isPropertyAccessExpression(receiver)) { members.unshift(receiver.name.text); receiver=receiver.expression }
      const target = ts.isIdentifier(receiver) && serviceTarget(receiver,members)
      if (target) {
        let actual = target.node
        if (ts.isIdentifier(actual)) actual = declaration(actual) || actual
        if (ts.isVariableDeclaration(actual)) actual = actual.initializer || actual
        delegates.push({ receiver:receiver.text,member:target.member,source:loc(actual),expression:actual.getText().slice(0,550),owner:target.owner,mechanism:depth===0?facts(actual,1):undefined })
      }
    }
    ts.forEachChild(at,visit)
  }
  visit(node)
  return { source:location,exposedAt,expression:text.slice(0,1000),ownedGuards:guards,normalReturns,capabilityCalls:[...new Map(calls.map(value=>[value.receiver+':'+value.line,value])).values()],serviceDelegations:[...new Map(delegates.map(value=>[value.source.file+':'+value.source.line,value])).values()],localCallees:[...new Map(localCalls.map(value=>[value.source.file+':'+value.source.line,value])).values()].slice(0,10),syntacticFallback:text.includes('??')||text.includes('return false')||text.includes('return undefined'),scope:'owned method syntax and explicit resolved receiver declarations; delegated unknown capabilities are not asserted incapable of failure' }
}
const inventory = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'specs/evidence/rust-m0r2-plugin-success/current-public-v232/inventory.json.gz'))))
const targets = inventory.contexts.filter(row => !row.id.startsWith('gui.client.')&&!row.id.startsWith('tui.client.')).map(row=>row.id)
targets.push(...['onCleanup','storage.store','storage.remove','log.write','serverEndpoints.get','windows.get','windows.list','windows.focused','windows.on','embeds.create','provide','add','list','t','plural'].map(method=>'main.'+method))
const entries = []
for (const id of targets) {
  const [surface,...parts] = id.split('.')
  let found = fields(roots[surface],parts)
  let strategy = 'actual-context-object'
  if (surface==='gui' && !found.length) { found = fields(roots['gui-factory'],parts); strategy='renderer-host-factory' }
  if (surface==='gui' && !found.length) { found = fields(roots['gui-api'],parts); strategy='renderer-HostApiFactories' }
  if (surface==='gui' && parts[0]==='ui') { found=fields(roots['gui.ui'],parts.slice(1));strategy='owned-renderer-ui-wrapper' }
  if (surface==='tui' && parts[0]==='data') {
    const overrides = fields(roots['tui-data-override'],parts.slice(1))
    found=overrides.length?overrides:fields(roots['tui.data'],parts.slice(1));strategy=overrides.length?'TUI-data-provider-override':'shared-client-solid-createData-result'
  }
  if (surface==='tui' && parts[0]==='keymap' && !found.length) { found=fields(roots['tui.keymap'],parts.slice(1));strategy='TUI-keymap-useState-receiver' }
  if (surface==='tui' && parts[0]==='keymap' && parts[1]==='mode') { found=fields(roots['tui.keymap.mode'],parts.slice(2));strategy='TUI-keymap-createMode-implementation' }
  if (surface==='tui' && parts[0]==='attention') { found=fields(roots['tui.attention'],parts.slice(1));strategy='TUI-attention-createTuiAttention-implementation' }
  if (surface==='tui' && parts[0]==='storage' && !found.length) { found=fields(roots['tui.storage'],parts.slice(1));strategy='TUI-storage-receiver' }
  if (id==='promise.rpc.register') { found=[identifier(promise,'register')];strategy='rpcFromEffect-own-register-implementation' }
  const implementations = found.map(facts).filter(Boolean)
  const attached = surface==='gui'?fields(roots['gui-attached'],parts).map(facts).filter(Boolean):[]
  entries.push({ id,strategy,status:implementations.length?'actual-implementation-source-joined':'unresolved-implementation-receiver',implementations,attachedTarget:attached,unresolved:implementations.length?null:'exact receiver/factory not statically resolved; do not infer from declared method name' })
}
const output = { revision,analysis:'TypeScript AST plus checker lexical declarations; explicit context/factory/receiver paths; no production evaluation or simulated outcomes',entries,counts:{total:entries.length,joined:entries.filter(entry=>entry.implementations.length).length,unresolved:entries.filter(entry=>!entry.implementations.length).length},unresolvedIds:entries.filter(entry=>!entry.implementations.length).map(entry=>entry.id),sourceHashes:[...files.values()].map(item=>({file:item.file,sha256:crypto.createHash('sha256').update(item.text).digest('hex')})).sort((a,b)=>a.file.localeCompare(b.file)) }
fs.writeFileSync(path.join(__dirname,'implementation-source.json.gz'),zlib.gzipSync(Buffer.from(JSON.stringify(output,null,2)+'\n'),{level:9}))
console.log(JSON.stringify(output.counts))
