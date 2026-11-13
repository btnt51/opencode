# Общий PUBLIC schema annex — v1.1.0

Все JSON UTF-8; hashes lowercase SHA256. Обязательные поля ниже; дополнительные поля допустимы, но не заменяют обязательные. `Ref={path:absolute,sha256:string,bytes:nonnegative_integer}`. Все ссылки digest-verified; private refs проверяются Root, тестер получает их публичные descriptors/attestation.

```text
Report={
 schema_version:1, task:"M0.25", contract_version:"1.1.0",
 baseline_commit:"3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
 accepted_bindings:Ref, fixture:Ref, oracles:Ref,
 operations:Operation[], captures:Capture[],
 profiles:Profile[], cleanup_audit:Ref,
 status:"complete"|"incomplete"
}
Operation={
 id:string, profile:"D01"|"C01"|"C02"|"C03",
 kind:"cli"|"http"|"cleanup",
 started_monotonic:number, completed_monotonic:number,
 result:object
}
Capture={
 id:string, operation_id:string, profile:string,
 phase:"dispatch"|"cold"|"settled",
 argv:string[], cwd:string,
 process:{pid:positive_integer,start_identity:string},
 result:{
  process_started:boolean,exit:integer|null,signal:integer|null,
  timed_out:boolean,reaped:boolean,elapsed_seconds:number,
  fallback_actions:object[],
  stdout_base64:string,stderr:StreamRecord
 },
 before:Snapshot, after:Snapshot,
 characterization:{state:string,accepted:boolean},
 functional:{complete:boolean,missing:string[]}
}
StreamRecord={
 bytes:nonnegative_integer,sha256:string,
 public_base64:string|null,private_original:Ref|null
}
Snapshot={
 configuration:FileRecord[],repository:FileRecord[],
 markers:FileRecord[],initial_cache_empty:boolean|null,
 initial_install_empty:boolean|null,initial_state_empty:boolean|null
}
FileRecord={
 path:string,present:boolean,type:"file"|"directory"|"symlink"|null,
 mode:integer|null,bytes_base64:string|null,sha256:string|null
}
Profile={
 id:string,namespace_id:string,
 initial_snapshot:Snapshot,
 capture_ids:string[],preparation_operation_ids:string[],
 cleanup_operation_ids:string[]
}
```

`kind:"http"` result:

```text
{
 method:"GET",path:"/api/integration"|"/api/plugin",
 query:{"location[directory]":"/sandbox/cwd"},
 authentication:"owned_basic",
 status:integer|null,headers:object,
 body_base64:string,complete:boolean,error:string|null,
 elapsed_seconds:number,attempt:positive_integer,
 ready:boolean
}
```

Preserve response headers/status before body; received chunks/partials survive read errors. Public bodies are sanitized only for explicitly declared secrets, with originals/hash bindings retained; inventory fields used by assertions cannot be removed.

`Bindings` содержит report/fixture/oracle hashes и chronological process mappings. `CleanupAudit`:

```text
{
 report_sha256:string,
 independently_observed:[{pid,start_identity}],
 reported_owned:[{pid,start_identity}],
 discovered_owned:[{pid,start_identity}],
 processes:[{pid,start_identity,nonrunning:boolean,reaped:boolean|null}],
 paths:[{path,absent:boolean}],
 sampling:{exhaustive:false,limitations:string[]},
 complete:boolean
}
```

Каждый reported/discovered owned process должен иметь physical result; mandatory CLI/service/controller identities — independent observation. Sampling limitations не скрываются. Cleanup complete требует все процессы nonrunning, все cleanup paths absent и фактическую финализацию каждого target capture.

Root перед финальным assertion GO публикует `Oracles`: точный D01 outcome, точные settled streams с исключительно declared path substitutions, допустимые cold state predicates/format rules и functional completeness rules. Эта публикация не добавляет captures и не превращает неполный cold inventory в функциональный успех.

# Paired amendment — BOTH M0.25 briefs v1.1.1

Requirements PCOLD01–06, seven captures and all acceptance criteria remain unchanged. Replace the cyclic report/audit binding with the following acyclic scheme.

## PUBLIC schema annex amendment — v1.1.1

Set `Report.contract_version` to `"1.1.1"`. Replace `CleanupAudit.report_sha256` with:

```text
capture_payload_sha256:string
```

Calculate it from exactly this object, using the corresponding final Report values:

```python
payload = {
    "baseline_commit": report["baseline_commit"],
    "operations": report["operations"],
    "captures": report["captures"],
    "profiles": report["profiles"],
}
canonical = (
    json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    + "\n"
).encode("utf-8")
```

`capture_payload_sha256` is the lowercase SHA256 of `canonical`. Array order remains significant.

The binding order is:

1. Finalize the capture payload and calculate its hash.
2. Finalize the cleanup audit containing that hash.
3. Finalize Report with its `cleanup_audit: Ref`.
4. Finalize Bindings referencing the completed artifacts.

Bindings has these required top-level keys:

```text
Bindings={
 report:Ref,
 fixture:Ref,
 oracles:Ref,
 accepted_bindings:Ref,
 cleanup_audit:Ref,
 process_mappings:ProcessMapping[]
}
ProcessMapping={
 profile:string,
 operation_id:string|null,
 role:"cli"|"service"|"controller"|"auxiliary",
 host:{pid:positive_integer,start_identity:string},
 namespace:{pid:positive_integer,start_identity:string}
}
```

Existing `Ref` definitions and identity/audit requirements remain unchanged. Report does not hash-bind Bindings; Bindings hash-binds the final Report. No SHA fixed point is required.

# Paired amendment — BOTH M0.25 briefs v1.1.2

Для трёх cold→settled профилей увеличить **последующую activation/readiness preparation** до одного абсолютного бюджета90s; каждый HTTP-запрос ограничен30s и оставшимся бюджетом. Это отдельно от неизменного cold CLI bound30s.

Последовательность сохраняется: integration GET → plugin GET. Повторять можно только полностью полученные валидные HTTP200-пары с ещё неготовым inventory. Timeout, transport/read/status/schema error завершает preparation неуспехом; последующая диагностика допустима отдельно, но не исправляет verdict.

Первый ready pair должен подтверждать полный ожидаемый S; только затем выполняется единственный settled CLI capture. Все длительности, ответы, частичные данные и неуспешные попытки сохраняются. Семь target captures, отсутствие предварительного warming и все cleanup/audit требования неизменны.

Это пересмотр заранее заданного бюджета для реальной cold activation, **не принятие R3 и не разрешение timeout как успешного исхода**. Наблюдение `No plugins found\n` пока остаётся сохранённым cold counterexample, без автоматического включения в окончательный oracle.

# Paired amendment — BOTH M0.25 briefs v1.1.3, PCOLD03/05

Для фиксированного corpus разрешены ровно два cold-состояния:

| Команда | Точный empty stdout |
|---|---|
| `plugin list` | `No plugins found\n` |
| `plugin list --builtin` | `No plugins found\n` |
| `plugin check` | `No package plugins found\n` |

Empty-состояние требует natural exit0, пустой stderr и отсутствующий setup-marker. Его verdict:

```json
{"characterization":{"state":"empty","accepted":true},"functional":{"complete":false,"missing":["fixture.server"]}}
```

Второе разрешённое состояние — полный canonical inventory, соответствующий независимо заданным fixture rows и правилам форматирования. S обязателен; для `--builtin` также обязателен `opencode.plan`. Verdict: `state:"complete"`, characterization accepted, functional complete, `missing:[]`. Полный inventory не должен сопровождаться утверждением об отсутствующем marker; требуется его точное объявленное содержимое.

Другие частичные строки, состояния, diagnostics или malformed output не разрешаются автоматически. D01 и settled streams фиксируются точными опубликованными oracle; settled empty не допускается. Успешная характеризация empty **не означает функциональную полноту** и не устанавливает Rust/native parity.

**Audit:** R4 сохраняется как фактическое наблюдение, но namespace collector не заменяет обязательный независимый sampler для D01. Для финальной квалификации нужен unchanged seven-target run с исправленным observer, запущенным до первого target. Остальные требования и scope неизменны.

# PUBLIC clarification — M0.25 v1.1.3, PCOLD01/04

No contract change or capture rerun is required. The fixture manifest’s `files` entries contain `path`, `mode`, `sha256` and `archive_member`; they do **not** require `bytes_base64`.

Obtain expected bytes from the declared member of the hash-verified opaque `repository.tar`. Verify its bytes against the manifest SHA256 and its mode against the declared mode. Compare `Snapshot.repository[*].bytes_base64` against those independently obtained bytes.

Do not derive expected bytes from capture snapshots, inspect plugin source semantics, or require an undeclared manifest field. The minimal correction belongs to the tester-owned validator; fixture and captured evidence remain unchanged.

# Единое PUBLIC уточнение к ОБОИМ briefs — M0.25 v1.1.4

1. `attempt` — номер **пары**, начиная с1 отдельно для каждого профиля. Последовательность endpoints: integration, plugin; номера соответственно `[1,1,2,2,…]`. Проверять чётное количество запросов, порядок, остановку после первого ready pair и единый90s бюджет по monotonic-времени, включая ожидания между запросами.

2. Integration `data` — массив, **не обязательно пустой**. Проверять envelope и точный `location.directory`. Его содержимое не является plugin-inventory oracle.

3. Plugin readiness использует:
   - S: `id:"fixture.server"`, `source.type:"package"`, `source.target` из fixture, `source.version` равен полному revision, `features.server:true`, `state.status:"active"`;
   - plan: `id:"opencode.plan"`, `source.type:"builtin"`, `state.status:"active"`.

   Не требуются top-level `target`, `revision` или `builtin`. Проверять directory также в plugin envelope.

4. `independently_observed` содержит **host generations**. Сопоставлять с `mapping.host`; `mapping.namespace` связывает namespace identity с capture identity и не обязан отдельно встречаться в host sampler.

5. `Report.status:"complete"` означает завершённую фиксацию обязательных captures/preparation/cleanup. Он совместим с cold `functional.complete:false`. Эти функциональные контрпримеры сохраняются отдельно; settled completeness остаётся обязательной.

6. Initial-empty flags проверяются в `Profile.initial_snapshot`. Marker отсутствует перед cold; перед/после settled требуется точный active marker. Fixture bytes берутся из проверенного tar member.

Для meaningful semantic-negative проверок сохранять согласованными нецелевые hash bindings при изменении семантики; иначе одна проверка payload-hash может скрыть отсутствие требуемого semantic guard. Отдельный negative для неверного hash сохраняется.

Это консолидированная корректировка checker predicates, без новых captures, ослабления oracles или повторного запуска приложений.

# PUBLIC clarification — existing PCOLD05 negative checks

- **False natural completion:** set `timed_out:true` consistently in both the selected capture’s `result` and its referenced CLI operation’s `result`. Preserve their equality, all other valid fields and recomputed non-target hashes. The natural-completion requirement must reject it.

- **Warming before cold:** move a complete preparation pair before its profile’s cold invocation, preserving integration→plugin order, valid durations, pair numbering and globally chronological operations. Recompute non-target hashes. The no-activation-before-cold requirement must reject it.

These are validator-only corrections. No capture rerun or artifact payload change is required. Immutable artifact `contract_version` remains `1.1.3`; brief clarification version remains `1.1.4`.

# Public readiness clarification

Compute readiness jointly from **active S with all required nested fields** and **active builtin `opencode.plan`**. Additional fields and entries are allowed.

A valid inventory containing active S but missing/inactive plan is **unready**, not a schema error; the reverse is also unready. Recorded `ready` must equal this joint predicate.

Existing scope, retry bounds and artifact versions remain unchanged. No new captures are required.
