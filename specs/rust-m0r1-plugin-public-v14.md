# Public normative annex v1.4 — M0-R1-CLI-PLUGIN

This explicitly changes the qualification profile to **settled inventory**.
Earlier public requirements remain except for the amendments below. Preserve
frozen manifest bytes, 36 case IDs, 65 plugin capture IDs and their ordering.
Raw report stays schema_version 1; bindings use contract_version `1.4`.

## Configuration, formatting and failed definitions

New CLI configuration created by TUI admission includes
`$schema:"https://opencode.ai/v2/cli.json"`. Preserve existing unrelated values
and comments. Duplicate admission remains byte-idempotent.

List columns retain maximum header/data widths, exactly two-space separators,
LF-only output and final LF. Padding does not create an empty VERSION column.

Failed-definition F appears as an ordinary successful list row with ID `-`,
VERSION `-`, SOURCE equal to its frozen target. Selected check prints exactly
`Server\n  TARGET (check failed)\n`, exit 1, empty stderr. No revision token is
reported for this failed definition. This corrects the earlier inferred A-version
expectation; successful package versions retain all previous checks.

## Recorded preparation

There are 33 inventory captures across 17 cases: argv[1] is list/check/update.
Before the first inventory preparation in each applicable case, launch source
profile `s` with argv suffix `["serve","--service"]`, cwd `/sandbox/cwd`, same
isolated environment and case namespace. Record this additional server launch
separately from plugin captures. Keep it alive through the case and use its actual
owned registration, never host service state.

Before EVERY inventory capture, request in order:

1. GET `/api/integration?location[directory]=/sandbox/cwd`.
2. GET `/api/plugin?location[directory]=/sandbox/cwd`.

Use actual owned URL/authentication. Integration success requires HTTP 200 with
a JSON location envelope and array data. Plugin success additionally requires
returned directory `/sandbox/cwd`; active builtin opencode.plan; each declared
configured valid server/dual plugin (including local J/TS) active with frozen ID,
exact source and expected installed version; failed F present with exact target,
failed state and absent ID/version. TUI-only packages impose no server requirement.
Q version is 1.0.0; local sources use declared server paths. U01 preparation before
U01-04 requires A; before U01-05/U01-06 requires B. U02 server inventory contains
no TUI package entry.

Retry the pair at 50 ms intervals within 15000 ms total; each HTTP request at
most 5000 ms. Record every attempt. Fail closed for unmet readiness, timeout,
transport error or malformed response. Complete preparation before the capture's
before-snapshot. Never retry or replace a captured plugin command.

## Added ordered operation schemas

Existing Git and marker operations are unchanged. New operations occur in the
same chronological case.operations array. Gen is measured namespace PID/start
identity, using the existing schema. Object field order is as below.

```text
ServerLaunch={
 id:CASE_ID+"-server-launch",
 case_id,phase:"run",namespace_id,kind:"server_launch",
 profile_id:"s",argv:["serve","--service"],cwd:"/sandbox/cwd",
 process_identity:Gen,
 stdout_base64,stderr_base64,
 exit_code:integer|null,signal:string|null,
 timed_out:boolean,output_limited:boolean,elapsed_ms:integer
}
HttpPreparation={
 id:CAPTURE_ID+"-ready-"+ATTEMPT_4DIGITS+"-"+ENDPOINT,
 case_id,phase:"run",namespace_id,kind:"http_preparation",
 capture_id,attempt:positive_integer,
 endpoint:"integration"|"plugin",
 process_identity:Gen,
 request:{method:"GET",path:"/api/integration"|"/api/plugin",
          location:{directory:"/sandbox/cwd"},authentication:"owned_service"},
 result:{status:integer|null,body_base64:string,error:string|null,
         elapsed_ms:nonnegative_integer}
}
```

HTTP operations identify their actual case controller and imply no new process.
Finalize launch terminal fields from actual teardown; preserve observed streams
and status. A teardown signal does not prove readiness. Credentials and
Authorization values never enter evidence. Response bodies are actual bytes,
never substituted summaries. ENDPOINT is integration/plugin; attempts start at
0001 per capture.

Bindings retain existing fields. Add server mapping role server, operation_id
equal to launch ID, capture_id null. Bind HTTP identity through actual control
mapping. CLI/run-Git mappings remain mandatory.

## Cleanup and qualification

Case physical cleanup generations equal reported case-scoped generations;
namespace mappings are a subset and all have cleanup proof. Shared physical
sets equal reported null-scoped sets. Exact path joins remain mandatory.

Separately bind an audit of ALL reported and independently discovered owned
resources, including extras and honest sampling limitations. This does not change
raw ownership or invent namespace mappings. Root independently audits mandatory
mappings, case lifetimes, descendant containment and physical absence.

Qualification enumerates 65 plugin captures, 17 server launches and actual HTTP
request count, alongside Git operations. Original failed capture remains failed.
Cold-start inventory remains open; this profile does not establish native Rust,
full CLI, full M0 or broader plugin parity.

## Readiness response bytes and retries

Both endpoints return a JSON envelope with required location.directory:

```json
{"location":{"directory":"/sandbox/cwd"},"data":[]}
```

Additional response fields are permitted. Integration data is an array and may
be empty; its contents are not an inventory oracle. Plugin data entries have
source, features and OBJECT-valued state. Illustrative shapes below belong to
separate fixtures; substitute IDs, paths, targets and OIDs from frozen inputs.

```json
[
  {"id":"opencode.plan","source":{"type":"builtin"},"features":{"server":true},"state":{"status":"active"}},
  {"id":"fixture.server","source":{"type":"package","target":"TARGET","version":"REVISION_A"},"features":{"server":true},"state":{"status":"active"}},
  {"id":"fixture.javascript","source":{"type":"local","path":"/sandbox/fixtures/j/server.js"},"features":{"server":true},"state":{"status":"active"}},
  {"id":"fixture.typescript","source":{"type":"local","path":"/sandbox/fixtures/ts/server.ts"},"features":{"server":true},"state":{"status":"active"}},
  {"source":{"type":"package","target":"F_TARGET"},"features":{"server":true},"state":{"status":"failed","error":"Nonempty diagnostic"}}
]
```

Other builtins may be present. Features may additionally contain true-valued tui
or rpc. Package source may additionally have outdated:true/updating:true. Failed
state may have string ref. Error wording/ref values are not frozen. Missing
ID/version means ABSENT property, never null. Valid package versions are full
frozen Git OIDs; Q uses 1.0.0. Local source.path matches frozen server_path. F
requires absent ID/version, exact package target and failed nonempty error.

For each attempt, record integration first. Only its HTTP200 valid envelope
permits the plugin request. If both envelopes are valid but inventory is not yet
ready, retain the responses, wait50ms and start the next numbered pair. Stop at
first ready pair. Any transport error, timeout, non200, malformed JSON or invalid
envelope terminates preparation immediately; no later success can erase it.
Respect both remaining total15000ms and individual5000ms limits. These rules also
apply to cases with no external packages: integration success and active
opencode.plan remain mandatory.

## Bound all-discovered physical audit

Bindings keep existing fields/envinputs. Require exactly one artifact ID
all-discovered-physical, kind cleanup. Absolute path/SHA bind indent-two UTF-8
JSON plus LF. Every case cleanup.evidence_ids and shared cleanup.evidence_ids
reference it. Exact case/shared joins remain required.

Ordered artifact fields:

```text
{schema_version:1,task:"M0-R1-CLI-PLUGIN",contract_version:"1.4",
 report_sha256:SHA,
 processes:PhysicalProcess[],paths:PhysicalPath[],
 independently_observed:Gen[],sampling_missed:Gen[],extra_processes:Gen[],
 extra_paths:absolute_path[],
 sampling:{method:"sampled_proc",exhaustive:false},pass:boolean}
Gen={pid:positive_integer,start_identity:nonempty_string}
PhysicalProcess={host:Gen,gone:boolean,reaped:boolean|null}
PhysicalPath={path:absolute_path,absent:boolean}
```

All arrays have unique entries; order is insignificant. Use full generations.
R=all reported cleanup generations, P=artifact physical generations,
O=independently_observed, RP=all reported owned paths, AP=artifact physical paths.
Require R subset P, O subset P, RP subset AP; sampling_missed=R minus O;
extra_processes=P minus R; extra_paths=AP minus RP. All mandatory CLI/run-Git/
server/control mapping hosts, case controllers and namespace-init hosts occur
in O. Auxiliary cleanup generations may be sampling_missed; never invent their
namespace mappings.

O contains actual independently observed owned generations, never copies of
producer observations. Root includes EVERY externally discovered owned generation
and physically audits it. Other independently discovered resources may extend
P/AP, visibly enumerated as extras. Exact report SHA agrees with bindings. Require
pass:true, all gone:true, all absent:true and existing waitability/reaping rules.
Protected originals never become cleanup targets. sampling.exhaustive:false
always discloses sampling limitations; success does not claim exhaustive runtime
observation or prove unobserved auxiliary namespace mappings.

Tester verifies public schema/digests/references/set relationships, including
negative omissions, wrong misses/extras, false physical results and missing
mandatory observations. Root separately attests actual independent observation
and physical absence. Neither data-only validation nor producer self-attestation
replaces that gate.

HTTP identity clarification v1.4: each HttpPreparation belongs to its actual case
controller. In CaseProof.processes require exactly one role:control mapping whose
host equals CaseProof.controller_host by full PID/start identity. Operation
process_identity equals that mapping's namespace generation. Other control
mappings are permitted. HTTP preparation creates no extra process mapping.

## Preparation marker boundary clarification (v1.4 unchanged)

Between previous capture.after and following capture.before, require identical
files except one narrowly permitted transition. Following capture must be an
inventory command with complete successful v1.4 preparation associated with its
capture ID. A declared valid server/dual setup marker may change ABSENT to PRESENT
only with exact canonical frozen ID/options/applicable installed revision bytes
and matching hash; preparation plugin response establishes that package active
with required source/version. Preparation occurs before the before-snapshot.

Configuration bytes and unaffected files remain identical. TUI markers stay
absent. Already present markers remain unchanged: no disappearance, changed bytes,
undeclared markers or changes before non-inventory captures. Required post-capture
marker observations remain mandatory. This permits evidenced activation only,
never arbitrary snapshot discontinuity.

Tester adds a positive absent-to-canonical activation example and negatives for
missing/failed/wrong-capture preparation, non-inventory boundary, configuration
mutation, wrong marker ID/options/revision, changed existing marker and TUI
creation. Scope, schemas, R1P01–08 and36/65 are unchanged.

## Initial preparation boundary (v1.4 unchanged)

The frozen fixture initial state is the predecessor of the first before-snapshot.
Apply the SAME narrow activation predicate there when the first capture is an
inventory command with complete successful preparation for that capture. Only
absent-to-present declared valid server/dual setup markers with canonical frozen
ID/options/applicable revision bytes and matching digest may appear, supported
by the required active inventory entry.

Preserve EVERY frozen input's bytes and mode, including present markers. Preserve
configuration presence/bytes/modes. Unknown paths remain prohibited, TUI markers
absent, existing markers unchanged. Non-inventory first captures receive no
exception. Snapshot integrity, command effects and post-capture observations stay
strict. This is not a general undeclared-input bypass.

Initial positives: L02 JS/TS, K01 local J and K02 Git server S. Seeded Q activation
is an ADJACENT A07 positive before list; A07 starts with add and keeps strict
initial input validation. Add negatives for missing/wrong/failed preparation,
wrong marker payload/digest, changed frozen input or config mode, unknown paths,
TUI markers and activation before non-inventory first capture. No fixture/schema,
case/step count or requirement revision is introduced.

Full-record continuity clarification v1.4, R1P04/R1P07: identical files means equal
snapshot records (path, mode, bytes and SHA). Reject mode-only adjacent changes
to configuration and present markers, with or without legitimate marker activation.
During allowed absent-to-canonical activation every unaffected record stays equal.
No fixed creation mode is introduced for a new marker. Keep the valid activation
positive and add mode-only negatives; all other guards and schemas stay unchanged.
