import { access, cp, mkdir, readFile, writeFile } from "node:fs/promises"
import { rmSync } from "node:fs"
import { spawn } from "node:child_process"
import os from "node:os"
import path from "node:path"
import { fileURLToPath } from "node:url"

// Usage: node run.mjs <pinned-checkout> <fixtureDir> <outputReport>
const args = process.argv.slice(2)
const buildOnly = args.at(-1) === "--build-only"
const sidecarCheckOnly = args.at(-1) === "--sidecar-check-only"
if (buildOnly || sidecarCheckOnly) args.pop()
const [checkout, fixtureDir, outputReport] = args.map((value) => path.resolve(value))
if (args.length !== 3) throw Error("usage: node run.mjs <checkout> <fixtureDir> <outputReport> [--build-only]")
const root = path.dirname(fileURLToPath(import.meta.url))
const evidence = path.resolve(root, "../http-complete-v232")
const cases = JSON.parse(await readFile(path.join(evidence, "public-cases.json"), "utf8"))
const projections = JSON.parse(await readFile(path.join(evidence, "sdk-projections.json"), "utf8"))
if (cases.revision !== "ec718a9f9ea590753fd6c88721eff165a9c8a7b7" || cases.cases.length !== 167)
  throw Error("pinned public-case contract does not match desktop evidence")

const temp = await fsMkdtemp(path.join(os.tmpdir(), "desktop-main-v232-"))
process.once("exit", () => rmSync(temp, { recursive: true, force: true }))
await mkdir(path.dirname(outputReport), { recursive: true })
const electron = process.env.ELECTRON_BIN ?? path.resolve(root, "../../../../rust/target/epic1-electron-4491/dist/electron")
const bun = process.env.BUN_BIN ?? path.join(os.homedir(), ".bun/bin/bun")
const desktopVersion = JSON.parse(await readFile(path.join(checkout, "packages/desktop/package.json"), "utf8")).version
if (desktopVersion !== "2.3.2") throw Error(`Expected pinned desktop 2.3.2, received ${desktopVersion}`)
const reportPath = path.resolve(outputReport)
const entry = path.join(temp, "main.ts")
const stub = path.join(temp, "builtins.ts")
const bundlePath = path.join(temp, "desktop-main.mjs")
const sidecarPath = path.join(temp, "sidecar.mjs")
const casesPath = path.join(temp, "public-cases.json")
const projectionsPath = path.join(temp, "sdk-projections.json")
const stagedFixture = path.join(temp, "fixture")
await mkdir(stagedFixture, { recursive: true })
await cp(fixtureDir, stagedFixture, { recursive: true })
await writeFile(path.join(stagedFixture, "public-cases.json"), JSON.stringify(cases))
await writeFile(path.join(stagedFixture, "sdk-projections.json"), JSON.stringify(projections))
await writeFile(casesPath, JSON.stringify(cases))
await writeFile(projectionsPath, JSON.stringify(projections))
await writeFile(stub, "export const builtins = []\n")

// The source plugin is authored by the test owner and is bundled before execution.
const plugin = path.join(stagedFixture, "plugin.cjs")
if (!(await access(plugin).then(() => true, () => false))) {
  const source = path.join(stagedFixture, "plugin.ts")
  const buildPlugin = path.join(temp, "build-plugin.mjs")
  await writeFile(buildPlugin, `
const result=await Bun.build({entrypoints:[${JSON.stringify(source)}],outdir:${JSON.stringify(temp)},naming:'plugin.cjs',target:'browser',format:'cjs',external:['electron','@opencode/plugin/gui','@opencode/plugin/gui/main','@opencode/client','@opencode/client/effect','effect','@opencode/schema/rpc','@opencode/plugin/rpc']});
if(!result.success){for(const log of result.logs) console.error(log);process.exit(1)}
`)
  const built = spawn(bun, [buildPlugin], { cwd: checkout, stdio: "inherit" })
  if (await wait(built) !== 0) throw Error("fixture plugin bundling failed")
  await writeFile(plugin, await readFile(path.join(temp, "plugin.cjs")))
}
const pluginCode = await readFile(plugin, "utf8")
const secret = `desktop-fixture-${process.pid}-${Date.now()}`
const basic = `Basic ${Buffer.from(`opencode:${secret}`).toString("base64")}`

await writeFile(sidecarPath, `
import http from 'node:http'; import { readFileSync } from 'node:fs'; import readline from 'node:readline'; import { isDeepStrictEqual } from 'node:util';
const cases=JSON.parse(readFileSync(${JSON.stringify(casesPath)},'utf8')).cases;
const pluginCode=${JSON.stringify(pluginCode)}; const secret=${JSON.stringify(secret)};
const seen=[]; const failures=[]; const discovery=[];
const progress=()=>process.stdout.write(JSON.stringify({type:'progress',seenCount:seen.length,caseCounts:Object.fromEntries(cases.map(x=>[x.sdkPath,seen.filter(item=>item.tag===x.sdkPath).length])),discoveryCount:discovery.length,failureCount:failures.length})+'\\n');
const server=http.createServer(async(req,res)=>{
 const u=new URL(req.url,'http://127.0.0.1');
 const authorizationMatched=req.headers.authorization==='Basic '+Buffer.from('opencode:'+secret).toString('base64');
 if(!authorizationMatched) failures.push({kind:'authorization',path:u.pathname});
 const chunks=[]; for await(const chunk of req) chunks.push(chunk); const bytes=Buffer.concat(chunks);
 const tag=req.headers['x-epic-case']; const item=cases.find(x=>x.sdkPath===tag);
 let body=null; if(bytes.length){try{body=JSON.parse(bytes.toString())}catch{body=[...bytes]}} else if(item?.bodyKind==='binary') body=[];
 const record=()=>discovery.push({method:req.method,path:u.pathname,query:[...u.searchParams.entries()],tag:tag||null,body,authorizationMatched});
 if(!tag) {record();progress()}
 if(!tag && req.method==='GET' && u.pathname==='/api/plugin') { res.setHeader('content-type','application/json'); res.end(JSON.stringify({data:[{id:'dm-fixture',source:{type:'local',path:'/tmp/fixture'},features:{gui:true},state:{status:'active'}}],location:{directory:'/tmp/fixture'}})); return; }
 if(!tag && req.method==='GET' && u.pathname==='/api/plugin/gui' && u.searchParams.get('id')==='dm-fixture') { res.setHeader('content-type','application/json'); res.end(JSON.stringify({data:{revision:'desktop-fixture-r1',code:pluginCode,options:{}},location:{directory:'/tmp/fixture'}})); return; }
 if(!tag && req.method==='GET' && u.pathname==='/api/event') { res.writeHead(200,{'content-type':'text/event-stream','cache-control':'no-cache','connection':'keep-alive'}); res.flushHeaders(); res.write(': heartbeat\\n\\ndata: '+JSON.stringify({id:'evt_gui_remaining',created:0,type:'server.connected',data:{}})+'\\n\\n'); return; }
 if(!tag && req.method==='GET' && u.pathname==='/api/experimental/session/ses_sdk/log') { if(u.searchParams.get('after')!=='5')failures.push({kind:'stream-query',path:u.pathname}); const selected={id:'evt_model',created:1717171717000,type:'session.model.selected',durable:{aggregateID:'ses_sdk',seq:6,version:1},data:{sessionID:'ses_sdk',model:{id:'claude',providerID:'anthropic'}}}; const synced={type:'log.synced',aggregateID:'ses_sdk',seq:6}; res.writeHead(200,{'content-type':'text/event-stream'});res.flushHeaders();res.write('data: '+JSON.stringify(selected)+'\\n\\ndata: '+JSON.stringify(synced)+'\\n\\n');res.end();return; }
 if(!tag && req.method==='POST' && u.pathname==='/api/rpc/fixture.tui-sdk/echo') { if(!isDeepStrictEqual(body,{input:{text:'owned'}}))failures.push({kind:'rpc-body',path:u.pathname});res.writeHead(200,{'content-type':'application/json'});res.end(JSON.stringify({output:{text:'echo:owned'}}));return; }
 if(!item){ failures.push({kind:'untagged',method:req.method,path:u.pathname}); res.writeHead(400);res.end('{}');return; }
 const trace={tag,method:req.method,path:u.pathname,query:[...u.searchParams.entries()],headers:Object.fromEntries([...Object.keys(item.headers),'x-epic-case'].map(k=>[k,req.headers[k]||''])),body,authorization:req.headers.authorization=== 'Basic '+Buffer.from('opencode:'+secret).toString('base64'),responseStatus:item.status,responseHeaders:item.status===204?{}:{'content-type':item.expectedResult==='bytes'?item.responseMedia||'application/octet-stream':'application/json'}}; seen.push(trace);progress();
 if(trace.method!==item.verb||trace.path!==item.path||JSON.stringify(trace.query)!==JSON.stringify(item.query)) failures.push({kind:'request-card',tag,method:trace.method,path:trace.path});
 for(const [name,value] of Object.entries(item.headers)) if((req.headers[name]||'')!==value) failures.push({kind:'header',tag,name});
 if(item.bodyKind==='none'&&bytes.length) failures.push({kind:'unexpected-body',tag});
 if(item.bodyKind==='json'&&!isDeepStrictEqual(body,item.body)) failures.push({kind:'body',tag});
 if(item.bodyKind==='binary'&&!isDeepStrictEqual(body,item.body)) failures.push({kind:'body',tag});
 if(item.status===204){res.writeHead(204);res.end();return}
 if(item.expectedResult==='bytes'){res.writeHead(item.status,{'content-type':item.responseMedia||'application/octet-stream'});res.end(Buffer.from(item.response||[]));return}
 res.writeHead(item.status,{'content-type':'application/json'});res.end(JSON.stringify(item.response));
});
server.listen(0,'127.0.0.1',()=>process.stdout.write(JSON.stringify({port:server.address().port,secret})+'\\n'));
let reports=0; const commands=readline.createInterface({input:process.stdin});commands.on('line',m=>{if(m==='report'||m==='snapshot'){if(++reports>3)return;process.stdout.write(JSON.stringify({type:m,seen,failures,discovery})+'\\n');return}if(m==='close'){commands.close();server.close(()=>{process.exitCode=0});server.closeAllConnections()}});
`)

if (sidecarCheckOnly) {
  await checkSidecar(sidecarPath, outputReport)
  await import("node:fs/promises").then(({ rm }) => rm(temp, { recursive: true, force: true }))
  process.exit(0)
}

await writeFile(entry, `
import { app, BrowserWindow } from 'electron'
import path from 'node:path'
import { isDeepStrictEqual } from 'node:util'
import { writeFileSync } from 'node:fs'
const cases=JSON.parse(${JSON.stringify(JSON.stringify(cases))})
const report={status:'failed',electron:process.versions.electron,arch:process.arch,platform:process.platform,checks:[],logs:[],cleanup:[]}
let controlledFinish=false
const bounded=(promise,ms,onTimeout)=>new Promise((resolve,reject)=>{const timer=setTimeout(()=>{try{onTimeout();reject(Error('bounded operation timed out'))}catch(error){reject(error)}},ms);promise.then(value=>{clearTimeout(timer);resolve(value)},error=>{clearTimeout(timer);reject(error)})})
const persistPartial=(reason)=>{if(controlledFinish)return;report.status='failed';report.failure=report.failure||reason;report.logsAtFailure=report.logs.slice();report.dmCheckCount=report.logs.filter(x=>x.message==='dm.check').length;writeFileSync(${JSON.stringify(reportPath)},JSON.stringify(report,null,2))}
process.on('exit',()=>persistPartial('Electron exited before the harness completed'))
app.on('before-quit',()=>persistPartial('Electron began quitting before the harness completed'))
const saveFailure=(error)=>{report.failure=String(error);report.failureStack=error instanceof Error?error.stack:undefined;report.logsAtFailure=report.logs.slice();writeFileSync(${JSON.stringify(reportPath)},JSON.stringify(report,null,2));console.error(report.failureStack||report.failure);app.quit()}
process.on('uncaughtException',saveFailure)
process.on('unhandledRejection',saveFailure)
app.disableHardwareAcceleration()
app.on('window-all-closed',()=>{})
app.setPath('userData',${JSON.stringify(temp)})
app.whenReady().then(async()=>{
 let child; let host; let window; let childClosing=false; let opened; let state; let clearIpcSink; const subscriptions=new Map()
 try {
  const { openDatabase }=await import(${JSON.stringify(path.join(checkout, "packages/desktop/src/main/storage/database.ts"))})
  const { createStateStore }=await import(${JSON.stringify(path.join(checkout, "packages/desktop/src/main/storage/state.ts"))})
  const { createHost }=await import(${JSON.stringify(path.join(checkout, "packages/desktop/src/main/plugin/host.ts"))})
  const { SidecarCredentials }=await import(${JSON.stringify(path.join(checkout, "packages/desktop/src/main/service/sidecar-credentials.ts"))})
  const { setIpcEventSink }=await import(${JSON.stringify(path.join(checkout, "packages/desktop/src/main/ipc-events.ts"))})
  report.checks.push({name:'pinned-electron-linux-arm64',passed:process.versions.electron==='44.9.1'&&process.arch==='arm64'&&process.platform==='linux'})
  const sidecarPath=${JSON.stringify(sidecarPath)}
  const { spawn }=await import('node:child_process'); const { createInterface }=await import('node:readline')
  child=spawn(process.env.OPENCODE_FIXTURE_NODE,[sidecarPath],{stdio:['pipe','pipe','pipe']})
  const lines=createInterface({input:child.stdout}); const messages=[]; const waiters=[]
  let childFailure
  const failWaiters=error=>{childFailure=error;while(waiters.length)waiters.shift().reject(error)}
  lines.on('line',line=>{const value=JSON.parse(line);if(value.type==='progress'){report.sidecarProgress={seenCount:value.seenCount,caseCounts:value.caseCounts,discoveryCount:value.discoveryCount,failureCount:value.failureCount};return}const waiter=waiters.shift();if(waiter)waiter.resolve(value);else messages.push(value)})
  child.stderr.setEncoding('utf8'); child.stderr.on('data',chunk=>{report.sidecarErrors=(report.sidecarErrors||[]).concat(chunk.trim()).filter(Boolean)})
  child.on('error',error=>failWaiters(Error(\`sidecar child error: \${String(error)}\`)))
  child.on('exit',(code,signal)=>{if(!childClosing&&!childFailure)failWaiters(Error(\`sidecar exited: code=\${code}, signal=\${signal}\`))})
  const nextMessage=()=>childFailure?Promise.reject(childFailure):messages.length?Promise.resolve(messages.shift()):new Promise((resolve,reject)=>waiters.push({resolve,reject}))
  const info=await bounded(nextMessage(),10000,()=>{throw Error('sidecar start timeout')})
  SidecarCredentials.set({url:'http://127.0.0.1:'+info.port,password:info.secret,port:info.port,hostname:'127.0.0.1'})
  const dbFile=path.join(${JSON.stringify(temp)},'desktop.sqlite'); opened=openDatabase(dbFile); state=createStateStore(opened.db)
  host=createHost({db:opened.db,state,cli:{},subscriptions,servers:new Map(),appState:()=>({status:'running',attempt:0}),restart:async()=>{},log:(message,data)=>report.logs.push({message,data}),write:(level,message,data)=>{report.logs.push({level,message,data});if(message==='dm.check')report.dmCheckCount=(report.dmCheckCount||0)+1}})
  await host.start()
  const hasCompleted=()=>report.logs.some(x=>x.message==='dm.complete')
  const quickDeadline=Date.now()+12000
  while(Date.now()<quickDeadline&&!hasCompleted()) await new Promise(r=>setTimeout(r,50))
  child.stdin.write('snapshot\\n'); let side=await nextMessage()
  if(!hasCompleted()&&side.seen.length){const deadline=Date.now()+78000;while(Date.now()<deadline&&!hasCompleted())await new Promise(r=>setTimeout(r,100));child.stdin.write('snapshot\\n');side=await nextMessage()}
  report.activationCompleted=hasCompleted()
  report.hostDiagnostics={installed:host.list(),ipc:host.snapshot('dm-fixture.echo',-1)}
  if(!report.activationCompleted){report.failure='plugin activation did not complete before diagnostic deadline';report.logsAtFailure=report.logs.slice()}
  if(report.activationCompleted){
   window=new BrowserWindow({show:false,width:640,height:480,webPreferences:{sandbox:false}})
   subscriptions.set('dm-fixture.echo',new Set([window.id]))
   const ipcEvents=[]
   clearIpcSink=setIpcEventSink((sender,event)=>{const windowID=BrowserWindow.fromWebContents(sender)?.id;if(event._tag==='PluginState')ipcEvents.push({windowID,_tag:event._tag,ipc:event.ipc,state:event.state});if(event._tag==='PluginEvent')ipcEvents.push({windowID,_tag:event._tag,ipc:event.ipc,name:event.name,data:event.data});return true})
   const caller={window:window.id,signal:new AbortController().signal}
   const before=host.snapshot('dm-fixture.echo',window.id)
   ipcEvents.length=0
   const ipcValue=await host.call({ipc:'dm-fixture.echo',method:'echo',input:'hi'},caller)
   const after=host.snapshot('dm-fixture.echo',window.id)
   const emitted=ipcEvents.slice()
   const withdrawValue=await host.call({ipc:'dm-fixture.echo',method:'withdraw'},caller)
   const withdrawn=host.snapshot('dm-fixture.echo',window.id)
   const expectedEvents=[{windowID:window.id,_tag:'PluginState',ipc:'dm-fixture.echo',state:'hi'},{windowID:window.id,_tag:'PluginEvent',ipc:'dm-fixture.echo',name:'changed',data:'hi'}]
   report.ipcControls={before,echo:ipcValue,after,emitted,withdraw:withdrawValue,withdrawn,passed:isDeepStrictEqual(before,{available:true,state:'ready'})&&ipcValue==='hi'&&isDeepStrictEqual(after,{available:true,state:'hi'})&&isDeepStrictEqual(emitted,expectedEvents)&&withdrawValue===undefined&&isDeepStrictEqual(withdrawn,{available:false})}
   report.ipcRoundTrip={input:'hi',output:ipcValue,passed:report.ipcControls.passed}
  }
  report.cleanup.push('stop-requested'); report.hostStopCalled=true; await host.stop(); report.cleanup.push('host-stopped')
  await new Promise(r=>setTimeout(r,100))
  child.stdin.write('report\\n'); side=await nextMessage(); report.requests=side.seen; report.sidecarFailures=side.failures; report.discoveryRequests=side.discovery
  const pluginEvents=report.logs.filter(x=>['dm.check','dm.complete','dm.cleanup'].includes(x.message))
  report.pluginEvents=pluginEvents
  const checks=pluginEvents.filter(x=>x.message==='dm.check').map(x=>x.data)
  const checkByID=new Map(checks.map(x=>[x.id,x]))
  const httpIDs=new Set(cases.cases.map(x=>'http.'+x.sdkPath))
  const nonHttpChecks=checks.filter(x=>!httpIDs.has(x?.id))
  const httpChecks=cases.cases.map(x=>checkByID.get('http.'+x.sdkPath))
  const cleanup=pluginEvents.filter(x=>x.message==='dm.cleanup').map(x=>x.data?.id)
  const discovery=side.discovery
  const hostWatch=discovery.some(x=>x.method==='GET'&&x.path==='/api/event')
  const logStream=discovery.some(x=>x.method==='GET'&&x.path==='/api/experimental/session/ses_sdk/log'&&isDeepStrictEqual(x.query,[['after','5']]))
  const rpcCall=discovery.some(x=>x.method==='POST'&&x.path==='/api/rpc/fixture.tui-sdk/echo'&&isDeepStrictEqual(x.body,{input:{text:'owned'}}))
  report.checks.push({name:'all-167-http-contract-checks',passed:httpChecks.length===167&&httpChecks.every(x=>x?.passed===true)})
  report.checks.push({name:'named-non-http-checks',passed:nonHttpChecks.length>0&&checks.every(x=>x?.passed===true)})
  report.checks.push({name:'ipc-controls-state-events-withdraw',passed:report.ipcControls?.passed===true})
  report.checks.push({name:'cleanup-order-b-then-a',passed:cleanup.length===2&&cleanup[0]==='B'&&cleanup[1]==='A'})
  report.checks.push({name:'ordinary-host-event-watcher',passed:hostWatch})
  report.checks.push({name:'session-log-stream-request',passed:logStream})
  report.checks.push({name:'typed-rpc-request',passed:rpcCall})
  report.status=report.activationCompleted&&side.failures.length===0&&side.seen.length===167&&new Set(side.seen.map(x=>x.tag)).size===167&&report.checks.every(x=>x.passed)?'passed':'failed'
  report.authorizationMatched=side.seen.every(x=>x.authorization)
  report.checks.push({name:'167-singleton-case-tags',passed:report.requests.length===167&&new Set(report.requests.map(x=>x.tag)).size===167})
  report.checks.push({name:'basic-authorization',passed:report.authorizationMatched})
  state.close(); state=undefined; opened.close(); opened=undefined
 } catch(error){if(!report.failure){report.failure=String(error);report.failureStack=error instanceof Error?error.stack:undefined;report.logsAtFailure=report.logs.slice()}} finally {
  const cleanupFailure=(step,error)=>{report.cleanupErrors=(report.cleanupErrors||[]).concat({step,error:String(error)});if(!report.failure)report.failure=\`cleanup failed during \${step}: \${String(error)}\`}
  if(host&&!report.hostStopCalled){report.hostStopCalled=true;try{await host.stop()}catch(error){cleanupFailure('host.stop',error)}}
  if(clearIpcSink)try{clearIpcSink()}catch(error){cleanupFailure('ipc-event-sink.dispose',error)}
  if(window&&!window.isDestroyed())try{window.destroy()}catch(error){cleanupFailure('window.destroy',error)}
  if(child&&child.exitCode===null){childClosing=true;try{const exited=new Promise(resolve=>child.once('exit',resolve));child.stdin.write('close\\n');child.stdin.end();await bounded(exited,2000,()=>{child.kill();throw Error('sidecar cleanup timed out')})}catch(error){cleanupFailure('sidecar.close',error)}}
  if(state)try{state.close()}catch(error){cleanupFailure('state.close',error)}
  if(opened)try{opened.close()}catch(error){cleanupFailure('database.close',error)}
  controlledFinish=true;writeFileSync(${JSON.stringify(reportPath)},JSON.stringify(report,null,2)); app.quit()
 }
})
`)

const lintConfig = path.join(temp, "no-undef.json")
await writeFile(lintConfig, JSON.stringify({ globals: { process: "readonly", Buffer: "readonly", URL: "readonly", console: "readonly", setTimeout: "readonly", clearTimeout: "readonly", AbortController: "readonly" }, rules: { "no-undef": "error" } }))
const lint = spawn(path.join(checkout, "node_modules/.bin/oxlint"), ["--config", lintConfig, entry], { cwd: checkout, stdio: "inherit" })
if (await wait(lint) !== 0) throw Error("generated Electron main entry failed no-undef lint")

const buildHelper = path.join(temp, "build.mjs")
await writeFile(buildHelper, `
const result=await Bun.build({entrypoints:[${JSON.stringify(entry)}],outdir:${JSON.stringify(temp)},naming:'desktop-main.mjs',target:'node',format:'esm',external:['electron'],define:{'import.meta.env.OPENCODE_CHANNEL':'"dev"','import.meta.env.OPENCODE_VERSION':${JSON.stringify(JSON.stringify(desktopVersion))}},plugins:[{name:'controlled-builtins-only',setup(build){build.onResolve({filter:/^@opencode\\/gui-plugins\\/main$/},()=>({path:${JSON.stringify(stub)}}))}}]});
if(!result.success){for(const log of result.logs) console.error(log);process.exit(1)}
`)
const build = spawn(bun, [buildHelper], { cwd: checkout, stdio: "inherit" })
if (await wait(build) !== 0) throw Error("desktop harness bundling failed")
const syntax = spawn(electron, ["--check", bundlePath], { cwd: checkout, env: { ...process.env, ELECTRON_RUN_AS_NODE: "1" }, stdio: "inherit" })
if (await wait(syntax) !== 0) throw Error("pinned Electron could not parse the bundled ESM main entry")

if (buildOnly) {
  await writeFile(reportPath, JSON.stringify({ status: "built", revision: cases.revision, cards: cases.cases.length }, null, 2))
  await import("node:fs/promises").then(({ rm }) => rm(temp, { recursive: true, force: true }))
  process.exit(0)
}

const child = spawn(electron, ["--no-sandbox", bundlePath], { cwd: checkout, env: { ...process.env, OPENCODE_FIXTURE_NODE: process.execPath, OPENCODE_CHANNEL: "dev", OPENCODE_VERSION: desktopVersion }, stdio: "inherit" })
const status = await waitFor(child, 180000, () => child.kill("SIGTERM"))
if (status !== 0) process.exitCode = status ?? 1
else if (JSON.parse(await readFile(reportPath, "utf8")).status !== "passed") process.exitCode = 1
await import("node:fs/promises").then(({ rm }) => rm(temp, { recursive: true, force: true }))

function wait(child) {
  return new Promise((resolve, reject) => {
    child.once("error", reject)
    child.once("exit", (code) => resolve(code))
  })
}
function waitFor(child, ms, expired) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { expired(); resolve(124) }, ms)
    child.once("error", (error) => { clearTimeout(timer); reject(error) })
    child.once("exit", (code) => { clearTimeout(timer); resolve(code) })
  })
}
function withTimeout(promise, ms, error) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(error()), ms)
    promise.then((value) => { clearTimeout(timer); resolve(value) }, (cause) => { clearTimeout(timer); reject(cause) })
  })
}
async function checkSidecar(sidecarPath, reportPath) {
  const child = spawn(process.execPath, [sidecarPath], { stdio: ["pipe", "pipe", "pipe"] })
  const { createInterface } = await import("node:readline")
  const lines = createInterface({ input: child.stdout })
  const queue = []
  const waiters = []
  let childFailure
  let errors = ""
  child.stderr.setEncoding("utf8"); child.stderr.on("data", (value) => { errors += value })
  child.on("error", (error) => { childFailure = error; while (waiters.length) waiters.shift().reject(error) })
  child.on("exit", (code) => { if (!childFailure) { childFailure = Error(`sidecar exited ${code}`); while (waiters.length) waiters.shift().reject(childFailure) } })
  lines.on("line", (line) => {
    const value = JSON.parse(line)
    if (value.type === "progress") return
    const waiter = waiters.shift()
    if (waiter) waiter.resolve(value)
    else queue.push(value)
  })
  const next = () => childFailure ? Promise.reject(childFailure) : queue.length ? Promise.resolve(queue.shift()) : new Promise((resolve, reject) => waiters.push({ resolve, reject }))
  let report = { status: "failed" }
  try {
    const info = await withTimeout(next(), 5000, () => Error("sidecar startup timeout"))
    const authorization = `Basic ${Buffer.from(`opencode:${info.secret}`).toString("base64")}`
    const baseUrl = `http://127.0.0.1:${info.port}`
    const response = await fetch(`${baseUrl}/api/plugin`, { headers: { authorization } })
    const listing = await response.json()
    const watcher = await fetch(`${baseUrl}/api/event`, { headers: { authorization } })
    const watcherReader = watcher.body.getReader()
    const watcherEvent = new TextDecoder().decode((await watcherReader.read()).value)
    await watcherReader.cancel()
    const logResponse = await fetch(`${baseUrl}/api/experimental/session/ses_sdk/log?after=5`, { headers: { authorization } })
    const logStream = await logResponse.text()
    const rpcResponse = await fetch(`${baseUrl}/api/rpc/fixture.tui-sdk/echo`, { method: "POST", headers: { authorization, "content-type": "application/json" }, body: JSON.stringify({ input: { text: "owned" } }) })
    const rpc = await rpcResponse.json()
    child.stdin.write("snapshot\n")
    const snapshot = await withTimeout(next(), 5000, () => Error("sidecar snapshot timeout"))
    const discovery = snapshot.discovery
    const paths = discovery.map((x) => x.path)
    const casesPassed = paths.join("|") === "/api/plugin|/api/event|/api/experimental/session/ses_sdk/log|/api/rpc/fixture.tui-sdk/echo" && discovery.every((x) => x.authorizationMatched)
    const streamsPassed = watcherEvent.includes('"id":"evt_gui_remaining"') && logStream.includes('"type":"log.synced"')
    const requestsPassed = JSON.stringify(discovery[2]?.query) === JSON.stringify([["after", "5"]]) && JSON.stringify(discovery[3]?.body) === JSON.stringify({ input: { text: "owned" } }) && rpc.output?.text === "echo:owned"
    report = { status: response.ok && listing.data?.[0]?.id === "dm-fixture" && casesPassed && streamsPassed && requestsPassed && snapshot.failures.length === 0 ? "passed" : "failed", firstRequest: discovery[0], discovery, pluginID: listing.data?.[0]?.id, hostWatcher: { method: discovery[1]?.method, path: discovery[1]?.path }, sessionLog: { method: discovery[2]?.method, path: discovery[2]?.path, query: discovery[2]?.query }, rpc: { method: discovery[3]?.method, path: discovery[3]?.path, body: discovery[3]?.body }, failureCount: snapshot.failures.length }
  } catch (error) {
    report.failure = String(error)
    if (errors) report.stderr = errors
  } finally {
    if (child.exitCode === null) {
      child.stdin.write("close\n"); child.stdin.end()
      await withTimeout(new Promise((resolve) => child.once("exit", resolve)), 2000, () => { child.kill(); return Error("sidecar cleanup timeout") }).catch(() => {})
    }
  }
  await writeFile(reportPath, JSON.stringify(report, null, 2))
  if (report.status !== "passed") throw Error("sidecar first-request check failed")
}
async function fsMkdtemp(prefix) {
  const { mkdtemp } = await import("node:fs/promises")
  return mkdtemp(prefix)
}
