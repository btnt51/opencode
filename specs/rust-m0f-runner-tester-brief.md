# Public tester brief v1.3 — M0F runner integration

Task instructions-corpus; requirements M0F01–08, extending M0F03.runner-gap.
Plan first. Apply rust-m0f-runner-public-contract.md v1.3 over public v1.2.
Read only these public contracts and owned tests; no production source, private
helpers/symbols, SQL, implementation reports/diffs/briefs or other test helpers.

CLI unchanged:
```
bun --no-env-file rust/tools/run-instructions-corpus.ts --describe
bun --no-env-file rust/tools/run-instructions-corpus.ts --baseline-root ABS --bun ABS [--case M0F01|M0F02|M0F03|M0F04|M0F05|M0F06|M0F07] [--output ABS]
```
Preserve all existing CLI/provenance/publication/fault tests. Seven cases/30
ordered clause identities/lanes remain; only runner expectation changes.

Public fixture data: the owned project AGENTS.md contains exactly the UTF-8
bytes of "M0F03 runner permission fixture.\n" (no BOM). Permissions change;
content remains identical before denial and after restoration. Both readable
and restoration SHA256 values equal the hash of those declared bytes. Recovered
primary context system text and correlated primary wire instructions contain
the exact marker "M0F03 runner permission fixture.". This does not depend on
path wrappers or trailing-newline rendering.

Supported control records Linux/nonzero effective UID, readable owned project
instruction SHA256, mode0 and real EACCES/EPERM. Exact control/restore/phase
nesting and references follow companion. Each phase references preceding actual
same-case operations; include all observations, never selected favorable subsets.
Blocked hook/provider arrays are empty; recovered arrays contain recovery requests.

Blocked prompt/wait resolve, original item stays pending; no original user,
delivery, baseline or model/HTTP/wire occurs. Execution failure has companion's
exact initialization-blocked error. Restoration records mode420/original hash.
SDK closes/reopens identical database/options/endpoint. Recovery uses same
Session/ID/text prompt resume:true then wait; one original enqueue/delivery/user,
empty inbox, success, initial core/instructions hash without chronological text.
Restored marker is present in actual primary context/wire; one primary and one
separate title correlate matching passive HTTP/wire observations.

Deduplicate durable events by ID, verify sequence and structured message identity.
Supported03 six passing clauses/exit0; full30passing/exit0. Unsupported controls
produce required unproven PROJECT_PERMISSION_DENIAL_UNSUPPORTED with actual
control references; selected03 five pass/one unproven, full29pass/one unproven,
exit3 absent failures. Real denial then wrong behavior fails/exit1. Operational/
cleanup failures cannot pass or become unsupported. Retain strict loaded-source/
Bun provenance, raw operation references, artifact/stdout equality, atomic
publication, permission restoration and truthful process/resource/state cleanup.

Own ONLY rust/e2e/test_m0f_instructions.py for affected v1.3 assertions,
new rust/e2e/test_m0f_runner_permission.py and fixtures/m0f-runner-permission/**
in continuation. Preserve every old negative check; no silencing/supersession.
You share the workspace; preserve others. Dependencies Python stdlib, supplied
Bun/Git and opaque root-supplied negative controls; no external credentials/models.
Author AST/syntax only; root runs app commands. From rust/:
```
PYTHONPATH=e2e python3 -m unittest -v test_m0f_runner_permission test_m0f_instructions
```
Return plan first, then changed paths/hashes, syntax results and public failures.
Shared workspace does not provide strict OS source isolation. Whole M0/native
Instructions/M3 remain open.

## Public SDK type clarification — ratified v1.3

Preserve actual response shapes: session.inbox.list returns an array;
session.context returns an array; message.list returns
{data:[...],cursor:{previous:string|null,next:string|null}}. Original user counts
come from message.list response.data. Blocked inbox contains original pending
item; blocked user page is {data:[],cursor:{previous:null,next:null}}. Blocked
context may contain execution-status information: require absence of the original
user, not an empty context. Recovered page.data contains exactly one original
{id,text,type:"user",time:{created:...}}.

Blocked failure event is session.execution.failed with
data:{sessionID,error:{type:"unknown",message:"Instruction initialization blocked by unavailable sources: core/instructions"}}.
Recovery terminates with session.execution.succeeded, not
session.execution.completed. Preserve event envelopes/sequences; log.synced is
the replay marker. This clarifies existing public types without schema/scope or
requirement changes.

## Ratified event/correlation details

Apply the matching companion clarification. log.synced lacks id/durable; context
hooks lack kind. Correlate identity/method/URL/body/shared headers/order while
retaining wire additions. Require recovery reopen between restore/resume, not
every open. Use structured IDs and exhaustive phase references including markers.
Current supported positive gate is mandatory; unsupported aggregation assertions
are conditional on genuine controls, with absent runtime coverage reported.
