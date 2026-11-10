# Public annex v1.1 — fixed debug reference

Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Public standalone fixtures: specs/rust-m0r1-debug-reference-inputs.json and
specs/rust-m0r1-debug-reference-expected.json. ROOT freezes their SHA before run.

Inputs header task:M0-R1-CLI-DEBUG-REFERENCE, contract_version:1.1, baseline_commit.
Ordered groups contain id,source_manifest_sha256,source_case_id,files (sandbox_path,
mode,SHA256,bytes_base64),server_launch_environment,environment_overlay,
environment_absent,actions. Expected groups contain complete frozen cli/http
records; assertions contain id,group,cli_ids,dimension. Select actions by ID.

Verified source manifests (Q=/home/btnt51/ai/opencode/rust/target/qualification):

| Version | Q-relative manifest | SHA256 |
| --- | --- | --- |
| 02 | m0r1-debug-inputs-v02-r1/manifest.json | 80117f166f4750f874710243154c4aa635a4a4d953463e4e84587f9839cf911d |
| 03 | m0r1-debug-inputs-v03-r1/manifest.json | 5aaeaaeb0f5e148c2647c5b180d4f4b8d298e14fb883fea3079b28fb20a3bcd3 |
| 04 | m0r1-debug-inputs-v04-r1/manifest.json | c3cd7dd3e0d4d5826893aa558015bdd7d6b1bef88e9b9bbf96742e2a8cc343b4 |

Independent sanitized expected sources Q/m0r1-debug-public-observations-vVV-r1.json:
O2 SHA f01535fc692edeeb66d50127d8cab17bfab9e8d455a0647b2d671862ecbc727d;
O3 SHA b58061fc55775d774610b2d88dff6b51a1809c1ee70130aa097b45b423c9deaa;
O4 SHA fbce1736fab60e86a575febbd57db10d6951d7881f7aec09ec3946deed65d9bf.
O2 cases are public_cli_observations; O3/O4 cases are cases. Freeze complete CLI
stdout_text/stdout_json/stderr_public/exit/signal and HTTP path/status/body.

| Assertion | Input/source | CLI ID | Dimension |
| --- | --- | --- | --- |
| D01 | P01/O2 | P01-001 | Bare debug help0/empty stderr |
| D02 | P02/O2 | P02-004 | Complete clean config |
| D03 | P02/O2 | P02-005 | Complete7default agents sortedbyID |
| C01 | P03/O2 | P03-004 | Complete15ordered entries/paths/usernames |
| C02 | E01/O3 | E01-004 | Custom directory/document |
| C03 | E01/O3 | E01-004 | Relative explicit file omitted |
| C04 | P05/O2 | P05-003 | Missing explicit file omitted successfully |
| C05 | E01/O3 | E01-004 | Pathless inline owned-inline last |
| C06 | E02-new/O3 | E02-new-004 | Exact5entries new disable |
| C07 | E02-legacy/O3 | E02-legacy-004 | Exact5entries legacydisable |
| C08 | E02-precedence/O3 | E02-precedence-004 | Exact15entries,newfalseoverrideslegacytrue |
| C09 | V01/O4 | V01-006 | Username owned-owned-env- |
| C10 | V01/O4 | V01-006 | Trimmed filetext/quotes/backslash |
| C11 | P06-missing-file/O2 | P06-missing-file-003 | CLI1/emptyout/public500diagnostic;bothHTTP500empty |
| C12 | E03/O3 | E03-004 | Mixedvalid/invalid,droppedunknown/shell,snapshots:false |
| A01 | V02/O4 | V02-007 | Complete8agents,alpha/projectoverlay,zeta,nobuild |
| A02 | V03/O4 | V03-007 | Complete10agents,nested/owned/legacymodebodies |
| R01 | P04/O2 | P04-003 | Complete redactionmatrix,presentationonly |
| R02 | V02/O4 | V02-006,V02-007 | Configredacted,agentsoriginalrequests |
| F01 | P07/O2 | P07-005 | --serverreject exactstreams/exit1 |
| F02 | P07/O2 | P07-006 | --standalonereject exactstreams/exit1 |

Default sorted IDs: build,compaction,explore,general,plan,summary,title.
R01 fourteen redacted bodypointers: apiKey,API_KEY,clientSecret,private_key,
authorization,cookie,nested/password,items/1/token,headers/plain,
headers/nested/plain,headers/items/1/plain,urls/user,urls/query,urls/bad.
All other frozenvalues retained incl numbers/bools/null,primitive arraystrings,
safe/FTP/embeddedURLtext. ConfigHTTPbytes/sourcehashes unchanged. R02 request
credentials remain original in agents. All expectations freeze before finalrun.

## Ordered actions/provenance v1.1

Activation groups: P02,P03,E01,E02-new,E02-legacy,E02-precedence,E03,V01,V02,V03.
Before ANY config/agent observation: serve,integrationGET,pluginGET, then existing
configGET,agentGET,configCLI,agentsCLI,repeatconfigGET,repeatagentGET.
The seven newly anchored groups insert <group>-activation and <group>-plugins;
all prior IDs remain. V01–03 keep their prior boundary IDs. Integration bounded
at5attempts/200ms delay/10srequest; retain every response. Integration/plugin200,
five required IDs active/no failedstate; no unrelated inventory equality/order.
No expected-value polling. Initial/final complete agent arrays equal frozen
records in original order, CLI equals same data sortedbyID.

P02/P03 old006 configread retained once;007 agentread added as previouslydefined,
with expectation_source_action_id:<group>-003 and action_provenance:
final_reference_added_read. Initial003/final007 expected agent responses for
seven new boundarygroups are frozen from prior r2 <group>-007, reportSHA
 db6b76e0a8cffa71f88d1a3932c0e8b8fc6f5bb94216dc27f7311ff25e4fae34.
Group-level expectation_sources binds provenance; no candidate values used.
New boundary expected records freeze request/status predicates only, complete
bodies captured; they do not invent inventory equality expectations.
P01 bareCLI; P04/P05/P06-missing-file serve,configGET,configCLI,configGET.
P07 parserCLI005/006 only, literal recordedURL, no server/HTTP. Those groups
unchanged. Exactly15groups/21assertions/26CLI/13servers/66HTTP excluding retries.
Early-startup variability remains outside this explicit-boundary reference.

## Public report schema1.1

Required fields: schema_version/contract_version:'1.1', task asabove,
profile:'reference',mode:prepare|preflight|qualify,status:complete|incomplete,
failure_code:string|null,reference_only:true,native_parity:false,
external_audit_pending:true,final_accepted:false,infrastructure_complete:boolean,
functional_pass:boolean|null,identity,inputs,raw_capture,groups,assertions,
cleanup,preservation. Identity pins baseline/source/runtime/hashverification.
Inputs binds public input/expected absolute paths+SHA256. Raw_capture binds path
andSHA256 of separate retained rawreport; tester NEVERopens it. --qualify emits
sanitizedpublicreport; explicit RAW_OUTPUT namesrawartifact, ROOTonlychecks it.

Qualifygroups exactly15 ininputorder. Each: id,server_launch_environment,
environment_absent,files(sandbox_path/mode/sha256),input_hashes_before,
input_hashes_after,cli,http,ordered_actions. CLIrecord exact publicfields:
id,argv,stdout_text,stdout_json(optionalvalidJSON),stderr_public,
stderr_private_trace_omitted,raw_stderr_sha256,raw_stderr_bytes,exit_code,
signal,timed_out,output_limited. Text preserves fullstdout. Stderr retains all
bytes unlessprivateframesoccur; then only publicfirstdiagnostic and rawhash/len.
C11publicstderr exactly ClientError: UnexpectedStatus: 500 plusLF.
HTTPrecord: id,method:'GET',path,status,body_text,body_json(optionalvalidJSON),
timed_out,output_limited,attempt(start1),optional expectation_source_action_id/
action_provenance. Bodies complete. EveryHTTPattempt hasuniqueID andorderedentry.
Ordered_actions: id,kind:server|cli|http,status:captured|failed; linksrecordsbyID.
Servermetadata staysraw. Assertions:21unique{id,group,result} records;
result:pass|fail. Cleanup accountsproducer-ownedprocesses/paths, retainedartifacts,
complete:boolean. Preservation binds protected before/afterverification.

NullHTTPstatus/failedaction/timeout/truncation preventscompletecapture; CLIexit1
forC11/F01/F02 is validcapturedoutcome. Prepare/preflight functional_pass:null;
qualify:trueonlyall21checks pass,falseonmismatch,nullifincomplete. Complete status
requiresidentity/captures/bounds/producercleanup but NEVERfinalacceptance.

## Independent public audit

DEBUG_REFERENCE_AUDIT: schema_version:'1.1',task,capture_report_sha256,
input_manifest_sha256,expected_fixture_sha256,status:pass|fail,
owned_process_generations:{checked_count,remaining_count},
owned_paths:{checked_count,remaining_count},
external_mappings:{required_count,matched_count},
protected_inputs:{checked_count,unchanged},retained_artifacts:[paths],errors:[],
sampling_exhaustive:boolean. Passrequireshashbindings,no remaininggenerations/
paths,allmandatorymappingsmatched,protectedunchanged,noerrors. ROOTsupplies this
AFTERcapture; productiondoesnotpredictit. TestsreadONLYpublicreport,fixtures,audit.
Finalacceptance requires capture+functional+independentaudit+tests+review.

## Mechanical v1.1 binding clarification

Report inputs exact keys: input_manifest_path,input_manifest_sha256,
expected_fixture_path,expected_fixture_sha256,prepared_manifest_path,
prepared_manifest_sha256. All paths absolute, SHA256 bind corresponding files.
Raw_capture exact keys path/sha256. No raw-length requirement beyond each CLI's
raw_stderr_bytes. The public expected fixture includes complete identity:
baseline_commit,baseline_root,tree,source_manifest(count/sha256),lockfile_sha256,
bun(path/sha256/version),resolved_dependencies(array). Compare complete frozen
values; report adds verified:true. No tester raw access is required.

Required active IDs explicitly: opencode.agent,opencode.config.agent,
opencode.config.reference,opencode.config.compatibility,opencode.config.worktree.
P07 literal --server value is http://127.0.0.1:49376 from previous public capture;
only parser rejection is asserted. No endpoint requests are authorized there.

Audit checked counts positive; remaining counts0, mappingsmatched==required,
protectedunchanged/noerrors. Required mappings cannot be0: at least the sum of
CLI actions and server_launch actions in frozen public inputs must be required;
checkedprocesscount>=requiredcount. ROOT independently verifies every required
mapping against raw evidence; tester only checks public evidence/bindings.

Public field types: input_hashes_before/input_hashes_after are maps from each
DECLARED input sandbox_path to observed SHA256 (full mutable runtime inventories
remain raw). Preservation summary has verified:boolean,unchanged:boolean,
input_manifest_sha256,expected_fixture_sha256; passing capture requires true flags
based on actual fixture verification. Independent audit covers broader protected
workspace/source inputs. Report.identity equals expected.identity plusverified:true.
Input action server_launch projects ordered_actions.kind server. Integration
attempt IDs may add -attempt-NN; ordered attempts link to logicalrequestbythat
suffix. Locate HTTP endpoints by path, never by opaque actionID text. C11private
stderrhash/length is evidencebinding, not an exact frozen expectation. AgentCLI
equals HTTP.data sorted by ID; HTTP data itself retains captured order.

Analyst additive clarification v1.1: public CLI records include optional
 two_space_JSON_with_final_LF:boolean whenever stdout_json exists. Derive it from
actual captured stdout text versus two-space serialization of actual parsed JSON
plus LF, never from the expected flag. Existing frozen fixtures/tests stay fixed.
