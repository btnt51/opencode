# Implementation brief v1.3 — M0F runner integration

Task instructions-corpus; requirements M0F01–08. Implement only
rust-m0f-runner-public-contract.md v1.3 over historical public v1.2. Do not edit
historical documents. Preserve CLI flags/schema_version1, seven cases,30 clause
IDs/order/lanes and all other29 semantics. Companion operation shapes and
supported/unsupported aggregation are normative.

Public fixture data: the owned project AGENTS.md contains exactly the UTF-8
bytes of "M0F03 runner permission fixture.\n" (no BOM). Permissions change;
content remains identical before denial and after restoration. Both readable
and restoration SHA256 values equal the hash of those declared bytes. Recovered
primary context system text and correlated primary wire instructions contain
the exact marker "M0F03 runner permission fixture.". This does not depend on
path wrappers or trailing-newline rendering.

Linux/nonzero effective UID: demonstrate readable owned project AGENTS.md,
chmod000, actual EACCES/EPERM before SDK creation. Record companion control.
Never elevate or touch global files. Use pinned SDK, existing isolated discovery
and deterministic provider profile. Create Session, prompt original ID/text,
wait, inspect inbox/user messages/context/durable log. Prompt/wait resolve;
initialization failure leaves original pending, no user/delivery/baseline and
no context/model/HTTP/provider request. Preserve exact public blocked error.

Restore0644, verify unchanged bytes, close SDK, reopen same database/options/
endpoint. Retry identical Session/ID/text with prompt resume:true, then wait.
Require one enqueue/delivery/original user, empty inbox, initial instructions
hash without chronology, success, restored marker in primary context/wire.
Separate/correlate one primary and one title request.

Publish exact control/restoration/blocked/recovered shapes; references bind actual
SDK/event/hook/provider operations, retain raw responses and deduplicate replayed
events. Unsupported capability is required unproven with
PROJECT_PERMISSION_DENIAL_UNSUPPORTED; real denial then wrong behavior fails.
Never classify unexpected operational errors as unsupported.

Technical context: current03 has library evidence and report assembly substitutes
unconditional unproven. Extend both, retaining library outcomes. Generic prompt
capture waits for provider arrival, so blocked phase needs completion without that
wait. Match actual NI05 owned-project profile and preserve M0F08 verification
before imports/across reopen; NI05 alone lacks this binding.

Production ownership ONLY rust/tools/run-instructions-corpus.ts and
rust/tools/instructions-corpus/** in continuation worktree. You are not alone;
preserve other edits. No tests, briefs/docs, application/baseline sources,
dependencies, SQL, private injection or broader migration edits.

Cleanup always attempts permission restoration, SDK/scopes, gates/streams/
listeners, process reaping and owned-state removal. Preserve independent flags
and original errors; cleanup failure fails report.

Supported03 six passes/exit0; full30passes/exit0. Unsupported failure-free03
five passes/one unproven; full29passes/one unproven,exit3. Root runs focused03,
full corpus, unchanged-case/negative regressions, independent suite, focused
strict type/lint, canonical check and final review. Author static checks only;
no app runtime. Native Instructions/full M0/M3 remain open.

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
