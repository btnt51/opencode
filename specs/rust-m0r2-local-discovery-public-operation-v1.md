# Public operation v1 — LOCAL01–06

Read with tester briefv1 and operational supplementv1a. Four fresh Bun children:
LOCAL_SUCCESS, LOCAL_EMPTY, LOCAL_HTTP_FAILURE, LOCAL_DECODE_SHOW_FAILURE.

Each uses separate owned cwd/config/data/cache/state/tmp/home/bin/log/repos under
/tmp. Clean startup environment, owned XDG paths,TMPDIR,OPENCODE_TEST_HOME; no user
credentials/proxies. Do not assign HOME or CODEX_HOME. Evidence outside deleted roots.

Start owned receiver serve({hostname:"127.0.0.1",port:0,...}) first; validate/save
numeric port before stop. Fully await owned configuration file before app startup:

```json
{"providers":{"lmstudio":{"settings":{"baseURL":"<origin>/lm/v1"}},"ollama":{"settings":{"baseURL":"<origin>/ol/v1"}},"vllm":{"settings":{"baseURL":"<origin>/vl/v1"}}}}
```

No apiKey/env/model overrides. Use real ServerProcess.start<never,never> inside
Effect.scoped, keep all app HTTP work inside that scope. Options:

```ts
const options = {
  hostname: "127.0.0.1",
  port: 0,
  password: "LOCAL_PASSWORD",
  database: { path: ":memory:" },
  models: { fetch: false, snapshot: true },
  config: { directory: ownedConfigDirectory, file: ownedConfigFile, project: false },
  fs: { filewatcher: false, fff: false },
} satisfies ServerOptions
```

Narrow app address._tag TcpAddress to read port. server.shutdown waits shutdown;
closing enclosing Effect.scoped performs disposal.

All app requests: Basic opencode:LOCAL_PASSWORD, query
location[directory]=<URL-encoded-owned-cwd>.
- GET /api/integration ->200 once, readiness/location activation.
- GET /api/model ->200,{location:{directory},data:[...]}; preserve full responses.
  Predicate uses id:string/providerID:string. Other records may exist; no full
  catalog/count equality.
- SUCCESS GET /api/provider/lmstudio,/ollama,/vllm ->200,same envelope. ID matches
  request; activation enabled; names LM Studio/Ollama/vLLM; package
  @opencode/ai/providers/openai-compatible; settings include configured baseURL,
  provider=id and apiKey:"".

## Receiver and first cycles

Every discovery request has no Authorization and empty query. Capture method,
path,query,headers/body and response before assertions. Cross-provider order free;
Ollama tags precedes show,vLLM health precedes models.

| Provider | Wire operation |
| --- | --- |
| LMStudio | GET /lm/api/v1/models |
| Ollama | GET /ol/api/tags,then POST /ol/api/show JSON exactly {"model":"local-ol-owned"} |
| vLLM | GET /vl/health,then GET /vl/v1/models only after successful health |

SUCCESS payloads (HTTP200 JSON unless noted):

```json
{"models":[{"type":"llm","key":"local-lm-owned","display_name":"Local LM","loaded_instances":[],"max_context_length":4096}]}
```

```json
{"models":[{"name":"local-ol-owned","model":"local-ol-owned","modified_at":"2026-01-01T00:00:00Z","size":1,"digest":"owned-digest","details":{"format":"gguf","family":"owned","parameter_size":"1B","quantization_level":"Q4"}}]}
```

```json
{"capabilities":["completion"]}
```

```json
{"data":[{"id":"local-vl-owned","owned_by":"vllm","max_model_len":4096}]}
```

vLLM health HTTP200 empty body.

| Scenario | LMStudio | Ollama | vLLM | First-cycle requests |
| --- | --- | --- | --- | --- |
| LOCAL_SUCCESS | valid | valid tags+show | health200+valid models | 5 |
| LOCAL_EMPTY | {"models":[]} | tags {"models":[]},no show | health200+models {"data":[]} | 4 |
| LOCAL_HTTP_FAILURE | HTTP500 | tags500,no show | health503,no models | 3 |
| LOCAL_DECODE_SHOW_FAILURE | 200 {"models":"invalid"} | valid tags,show500 | health200+models200 {"data":"invalid"} | 5 |

17 first-cycle requests total. Record later periodic probes separately, never
substitute them for first-cycle evidence or assert17 as the whole-process count.

## Availability observations

Only owned pairs matter: (lmstudio,local-lm-owned),(ollama,local-ol-owned),
(vllm,local-vl-owned). Full metadata/catalog is outside this result.

1. After readiness, await first-cycle receiver observations ≤15s. Unexpected wire
   method/path/query/auth/body fails. Preserve first-cycle completion timestamps.
2. Preserve full /api/model responses before each predicate. Every HTTP status200.
3. SUCCESS poll every100ms ≤10s after first-cycle completion until all three pairs
   appear. This bounded pre-assertion observation is not retrying a failed check.
4. Other scenarios: three snapshots no earlier than1s/2s/3s after last first-cycle
   responses; no owned pairs in any snapshot.
5. Negative provider absence is not asserted: explicit configuration may enable
   provider even when discovery fails. The result is limited to the captured snapshots.
6. Subsequent periodic30s probes remain separate. Refresh/recovery/full metadata
   remain later tasks.

## Cleanup and operations

Persistent start/end markers surround actual app scope disposal; parent independently
supervises10s. Then stop fixture and prove both saved app/fixture ports refuse real
TCP with exact ECONNREFUSED before child exit. Record timestamps,PIDs,exit,reap,
first operation error and cleanup error separately. Bound child120/native480/
parent510 seconds including independently supervised remover and termination/reap.
Real setup-collision/prior-failure/root/route regressions per supplementv1a.

Retain raw user/mount/PID/net IDs,PID1 membership,link/address,explicit -4/-6 route
JSON before validation or Bun imports. Only UP lo,127/8 and::1/128,with no defaults.
No fallback to host namespace. Disjoint immutable readiness/runtime directories;
current matching PASS readiness/input hashes before target,exclusive runtime claim.

Coordinator supplies the parent with host namespace readlink values via
DR_HOST_NS_USER,DR_HOST_NS_MNT,DR_HOST_NS_PID,DR_HOST_NS_NET. Parent PATH and these
proof bindings are available inside isolation; Bun children retain their separate
clean owned environment. Compare host/current IDs and private PID1 before imports.

Coordinator only: strict own typecheck; real Python regressions; Python ast.parse;
Bun.Transpiler TS parse without execution/imports; isolated --run; canonical check.
Parser command from own directory:

```sh
/home/btnt51/.bun/bin/bun -e 'new Bun.Transpiler({loader:"ts"}).transformSync(await Bun.file("runner.ts").text())'
```

Persist stdout/stderr/exit/hashes before failure. First failed gate stops attempt;
no retry/deleting artifacts. Matching PASS reuse requires exact covered hashes.
