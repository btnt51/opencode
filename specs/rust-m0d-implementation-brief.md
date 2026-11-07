# M0D runtime HTTP probe v1.1

M0D01: Public command bun --no-env-file <absolute-repo>/rust/tools/probe-http-runtime.ts --run from any cwd. Real application, isolated temporary state/config/data/cache/tmp, in-memory database, no provider calls/user state. Cleanup streams, scope and temporary files. Never mutate HOME.

M0D02: baseline.commit 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. runtime.operations136, paths113, routes length136 [{method,path,operation_id}] sorted lexical method/path/id, unique. differences:{baseline_only:[],runtime_only:[]}. Exact comparisons against pinned OpenAPI. Include POST /api/experimental/fs/write experimental.fs.write, POST /api/location/reload location.reload, GET /api/pty/{ptyID}/connect pty.connect, GET /api/experimental/persistent-pty/{ptyID}/connect persistentPty.connect.

M0D03: All136 operations requested unauthenticated with safe concrete path placeholders, no body/tickets/query auth =>401. Unknown GET /__m0d_missing__ unauthenticated must404, otherwise mass401 cannot qualify route registration. Authenticated GET /api/info200 version m0d-probe, authenticated unknown404. Authenticated /api/event200 text/event-stream with first completed SSE data frame type server.connected, then cancel reader. No websocket upgrades.

M0D04: --run only; missing/unknown/repeated args exit2 empty stdout concise stderr without boot. Success exit0 JSON+LF schema_version1 baseline:{commit}, status:pass|fail, runtime:{operations,paths,routes}, differences:{baseline_only,runtime_only}, route_auth:{checked:136,unauthorized:136,unknown_status:404,qualified:true}, checks:[{name,status,http_status}] names info/unknown_authenticated/event expected pass and200/404/200, cleanup:{scope_closed:true,temp_removed:true}, limitations:string[]. Qualified only when all counts and unknown control pass. Observed discrepancy JSON fail exit1; fatal boot/deadline exit1 empty stdout concise stderr. Overall120s timeout, process cleanup. No passwords/environment/temp absolute paths/event bodies in report. Test timeout150s. Runtime stderr may include upstream diagnostics.

M0D05: limitations explicit: auth boundary only qualified with unknown404; domain semantics, websocket upgrade, consumers, Rust parity and full M0 unqualified. Strict tool typecheck, CI e2e, canonical root bun check. No remote CI claim.

Production owner only rust/tools/probe-http-runtime.ts and optional probe-http-runtime-worker.ts. Use public ServerFetch.make, real createRoutes no mocks/simulation/service overrides. Set XDG, OPENCODE_TEST_HOME,TMPDIR before dynamic application import; disable project config/models fetch/watchers/fff; empty config, private password. Runtime-served /openapi.json not standalone OpenApi.fromApi. Read immutable Git baseline. Close Effect scope and streams before removing temp. No Server/Core/Protocol/Client changes. Coordinator owns docs/CI/briefs. Unexpected runtime outcome route to analyst, do not weaken contract.

## v1.1 analyst amendment
M0D05 adds coordinator-owned rust/tools/tsconfig.http-runtime.json and strict command bun node_modules/@typescript/native-preview/bin/tsgo.js -p rust/tools/tsconfig.http-runtime.json. Public behavior unchanged.
Runtime worker remains lazy through computedURL, with erased named type-only effect imports and consistent module mapping.
