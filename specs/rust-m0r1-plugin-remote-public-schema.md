# PUBLIC corpus/operation annex — M0.26 v1.0.0

`P` is the approved immutable source-runtime argv prefix. Every target command uses cwd `/sandbox/cwd`. Separate R/G namespaces persist through their respective sequences.

| Step | R suffix | G suffix | Remote phase |
|---|---|---|---|
| 01 | `plugin add R` | `plugin add G` | A available; fresh cache |
| 02 | `plugin check` | `plugin check` | A current |
| 03 | `plugin check R` | `plugin check G` | Publish B / move `moving` toB first |
| 04 | `plugin update R` | `plugin update` | B available |
| 05 | `plugin check R` | `plugin check G` | B current |
| 06 | `plugin check` | `plugin check` | Declared resolution endpoints return503 |
| 07 | `plugin update R` | `plugin update G` | Same controlled failure |
| 08 | `plugin add m0r1-remote-missing@1.0.0` | `plugin add git+http://127.0.0.1:GIT_PORT/missing.git#moving` | Missing resource404 |
| 09 | `plugin remove R` | `plugin remove G` | Restore healthy endpoint first |
| 10 | `plugin remove R` | `plugin remove G` | Already absent |

The profile contains only one remote target plus one unrelated sentinel. Omitted selection therefore exercises the declared configured set, without an uncontrolled multi-plugin race.

Root publishes before dependent writing:

- opaque registry A/B tarballs, metadata phases and hashes; package name/version/entrypoints and exact expected marker bytes;
- opaque real bare Git repository, complete file inventory, commitsA/B and ref-transition operation;
- sentinel/configuration bytes/modes;
- request route map and endpoint failure policy.

For HTTP Git, a bare repository with `git update-server-info` and real HTTP-served `HEAD`, refs and objects is acceptable. Successful remote resolution must be corroborated by actual requests and installed bytes; a bare server process alone is insufficient.

**Artifact schema:** reuse M0.25 public schema names and definitions, with `task:"M0.26"`, `contract_version:"1.0.0"`, profile IDs `R`,`G`, and capture IDs `R01…R10,G01…G10`. Add:

```text
transport_requests:[{
 id,profile,phase,
 started_monotonic,completed_monotonic,
 method,path,status,
 response_bytes,response_sha256,
 complete,error
}]
transitions:[{
 id,profile,kind:"publish_registry_B"|"move_git_ref_B"|
                  "resolution_failure"|"restore_healthy",
 before,after
}]
```

Extend allowed operation kinds with `transport_request` and `fixture_transition`; their results reference these records. Preserve raw protocol artifacts privately where necessary.

The acyclic audit payload includes exactly:

```text
{baseline_commit,operations,captures,profiles,
 transport_requests,transitions}
```

Canonical UTF-8 serialization: `json.dumps(...,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n"`. Audit stores its SHA256; Report references finalized audit; Bindings references finalized Report. Host and namespace identities remain distinct.

Exact error exits/messages, request multiplicities and removal-readiness sequence are **capture-pending**, not guessed acceptance oracles. Root first confirms the bounded fixture works, then publishes a paired oracle amendment before final replay assertions. Five residual records may close after qualification; the three parameter records retain IDs/variants under M0.29.

# PUBLIC TESTER amendment — M0.26 v1.0.1 (transport superseded by v1.0.2 below)

После `plugin remove TARGET` (09):

1. authenticated `POST /api/location/reload` с encoded query `location[directory]=/sandbox/cwd`, без тела →204;
2. GET integration→plugin readiness;
3. require active plan и sentinel, remote plugin отсутствует;
4. выполнить10 repeat remove; configuration bytes должны остаться неизменными.

Sentinel: opaque accepted local J, ID `fixture.javascript`, fixture directory `/sandbox/fixtures/j`, exact manifest-bound server path и marker. Его source/config/marker сохраняются; не исполнять и не анализировать fixture source в replay validator.

Installed `version` означает resolved version: registry1.0.0/1.1.0 либо полный Git commit. `package_version` — отдельное значение из package.json; для Git оно не обязано совпадать с commit.

Протокольные/installed/snapshot schemas ниже нормативны. Root публикует их вместе с inputs; final stream assertions ждут capture-oracle amendment.

# Самостоятельный PUBLIC schema annex — M0.26 v1.0.1

Все mandatory поля указаны; extras допускаются. JSON UTF-8. Hashes — lowercase SHA256. Времена — monotonic seconds, durations неотрицательные.

```text
Ref={path:absolute_string,sha256:string,bytes:integer}
Identity={pid:positive_integer,start_identity:nonempty_string}
FileRecord={path:string,present:boolean,type:"file"|"directory"|"symlink"|null,mode:integer|null,bytes_base64:string|null,sha256:string|null}
Installed={target:string,version:string|null,package_version:string|null,active_generation_path:string|null,files:FileRecord[]}
```

`Installed.files[*].path` относителен package root; `active_generation_path`, если присутствует, абсолютный namespace path. Для отсутствующей установки `version/package_version/active_generation_path:null`, `files:[]`. Для установленной версии exact expected files/hashes берутся из verified opaque fixture archive, не из capture.

```text
Snapshot={configuration:FileRecord[],sentinel_files:FileRecord[],markers:FileRecord[],installed:Installed[],inventory_operation_id:string|null}
Result={process_started:boolean,exit:integer|null,signal:integer|null,timed_out:boolean,reaped:boolean,elapsed_seconds:number,fallback_actions:object[],stdout:StreamRecord,stderr:StreamRecord}
StreamRecord={bytes:integer,sha256:string,public_base64:string|null,private_original:Ref|null}
Operation={id:string,profile:"R"|"G",kind:"cli"|"http"|"cleanup"|"transport_request"|"fixture_transition",started_monotonic:number,completed_monotonic:number,result:object}
Capture={id:"R01"… "R10"|"G01"… "G10",operation_id:string,profile:"R"|"G",argv:string[],cwd:"/sandbox/cwd",process:Identity,before:Snapshot,after:Snapshot,result:Result}
Profile={id:"R"|"G",namespace_id:string,initial_snapshot:Snapshot,capture_ids:string[],cleanup_operation_ids:string[]}
```

`inventory_operation_id` ссылается на настоящий GET plugin result, не synthesized inventory. Initial snapshot дополнительно содержит `initial_cache_empty:true`, `initial_install_empty:true`, `initial_state_empty:true`.

HTTP operation result:

```text
{method:"GET"|"POST",path:string,query:{"location[directory]":"/sandbox/cwd"},authentication:"owned_basic",status:integer|null,headers:object,body_base64:string,complete:boolean,error:string|null,elapsed_seconds:number,request_timeout_seconds:number,attempt:positive_integer|null,ready:boolean|null}
```

Readiness `attempt` — номер пары: `[1,1,2,2,…]`. Integration `data` — array, не обязательно пустой. Plugin ready predicate:
- active `opencode.plan`, `source.type:"builtin"`;
- active sentinel with exact bound local source;
- ожидаемый remote `source.target/version` либо его отсутствие после removal.

Both envelopes требуют exact location; valid-unready retry разрешён, failed/incomplete response — preparation failure.

```text
TransportRequest={id:string,profile:"R"|"G",phase:string,protocol:"http"|"git",started_monotonic:number,completed_monotonic:number,method:string|null,path:string,query:string,status:integer|null,response_bytes:integer,response_sha256:string,complete:boolean,error:string|null,private_transcript:Ref|null}
```

Для HTTP: actual method/path/query/status обязательны. `query` — raw query без `?`, либо `""`. Root фиксирует, к какому capture/activation interval относится запрос. Лишние/повторные внутренние fetches сохраняются; их точная кратность пока не oracle. Git-daemon schema branch is superseded by v1.0.2.

```text
Transition={id:string,profile:"R"|"G",kind:"publish_registry_B"|"move_git_ref_B"|"resolution_failure"|"restore_healthy",started_monotonic:number,completed_monotonic:number,before:object,after:object}
Report={schema_version:1,task:"M0.26",contract_version:"1.0.2",baseline_commit:PIN,accepted_bindings:Ref,fixture:Ref,oracles:Ref,operations:Operation[],captures:Capture[],profiles:Profile[],transport_requests:TransportRequest[],transitions:Transition[],cleanup_audit:Ref,status:"complete"|"incomplete"}
```

`status:"complete"` означает завершённые capture/evidence/cleanup, не самостоятельное утверждение полной parity.

```text
Bindings={report:Ref,fixture:Ref,oracles:Ref,accepted_bindings:Ref,cleanup_audit:Ref,process_mappings:[{profile:string,operation_id:string|null,role:"cli"|"service"|"controller"|"endpoint"|"auxiliary",host:Identity,namespace:Identity}]}
CleanupAudit={capture_payload_sha256:string,independently_observed:Identity[],reported_owned:Identity[],discovered_owned:Identity[],processes:[{pid,start_identity,nonrunning:boolean,reaped:boolean|null}],paths:[{path,absent:boolean}],sampling:{exhaustive:false,limitations:string[]},complete:boolean}
```

Sampler identities — host generations. All reported/discovered owned resources require physical results; mandatory CLI/service/controller/endpoint ownership independently observed.
Audit hash canonicalizes exactly `{baseline_commit,operations,captures,profiles,transport_requests,transitions}`.
`json.dumps(sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n"` encoded UTF-8. Audit finalized first, Report references audit, Bindings references final Report.
Fixture manifest must explicitly bind archives/files, registry metadata phases/routes, package IDs/versions, Git commits/ref states, sentinel/config/npmrc bytes/modes and exact environment. No undeclared fixture properties are presumed. Root freezes this manifest before dependent writing; exact errors and failure-state effects remain capture-gated.

# Дополнение к ОБОИМ briefs — M0.26 v1.0.2

Git transport возвращается к настоящему HTTP-served bare repository. Нормативные targets:

```text
R = m0r1-remote-plugin@^1.0.0
registry = http://127.0.0.1:49376/

G = git+http://127.0.0.1:49377/plugin.git#moving
missing G = git+http://127.0.0.1:49377/missing.git#moving
```

Root обслуживает real bare Git repository через HTTP после `git update-server-info`; после движения `moving` A→B обновляет опубликованные server-info файлы. Первоначальные Git-object GETs и установленный commit/точные package bytes совместно доказывают настоящий remote fetch. Один запущенный HTTP server этого не доказывает.

Для обоих endpoints `TransportRequest.protocol:"http"`; actual method/path/raw query/status, response length/hash, completeness/error обязательны. Git-daemon вариант, `git-upload-pack` method и `status:null` не используются.

Failure phases: registry resolution requests →503; HTTP Git requests →503; объявленные missing resources →404. Все фактические запросы сохраняются, без заранее выдуманной точной кратности.

Сохраняются standalone schema v1.0.1, различие resolved `version`/`package_version`, private `.npmrc`, Git environment, removal reload/readiness recipe и20 captures. `Report.contract_version:"1.0.2"`.

Scratch Git clone допустим отдельно в preparation namespace/cache и не заменяет доказательство fetch во время target capture. Root замораживает fixture archive до приложений. Дальнейших переключений протокола без фактического capability failure не требуется. Production writes NONE.
