# TESTER BRIEF v1.1.0 — M0.03.h

Plan first. Public CLI/HTTP/PTY only, no production source/process internals/DBs.
**ROOTH01:** bare auto prompt; **ROOTH02:** existing-session auto prompt;
**ROOTH03:** streaming/durable counts; **ROOTH04:** truthful evidence/cleanup.

## Two independent cases

H01 fresh state: PREFIX --server U --prompt ROOTH_HOME_INPUT. No session seed.
H02 separate fresh state; POST /api/session JSON:

```
{"title":"ROOTH_PROMPT","agent":"rooth","model":{"providerID":"rooth","id":"local"},"location":{"directory":"ABS_Q_CWD"}}
```

200/{data:SessionInfo}; retain opaque ID. Launch
PREFIX --server U --session ID --prompt ROOTH_SESSION_INPUT.

No Enter/manual submission/test retry. H01 may expose cold-start limitation: retain
failure, never label it alternative success. H02 does not replace H01.

## Success criteria

Exactly one local completion request, model local/stream:true, user content includes
case marker. Record other request fields; do not require exact system/tools payload.
After first chunk flush, require STREAM_FIRST in actual VT viewport BEFORE releasing
fixture completion barrier. Then visible STREAM_FIRST STREAM_LAST. No keyboard input
except normal quit. Both120×30/160×30 supported for capture.

Use public list to discover H01’s sole new session; H02 retains seeded ID. Exactly
one user containing exact case text, one completed assistant whose text parts join
to STREAM_FIRST STREAM_LAST, no error. Other bookkeeping message types allowed.
Empty inbox/active after completion. Full wire/config/catalog details and SSE/barrier
are in [shared public fixture](fixtures/rust-m0r1-root-tui-h/provider-contract.md).
Read that companion as part of this public contract.

## Inputs/runtime

ROOT_TUI_COMMAND_JSON is complete opaque CLI prefix array. Append public args.
ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON is complete status argv; no suffix/preload added.
ROOT_TUI_SOURCE_RUNTIME_JSON has existing bunfig/tsconfig paths+hashes/node_modules_path.
ROOT_TUI_ARTIFACT_DIR output; coordinator supplies pyte dependencies via PYTHONPATH.

Actual HOME, owned app/config/XDG/temp/cwd; remove real provider credentials, disable
updates/model fetching. Install exact supplied runtime first, then config into owned
Q/config/opencode.json. No provider packages/installations or app changes.
Run source status without explicit preload => stopped+LF; prefix --version =>
opencode vlocal+LF; both0/empty stderr. Genuine prefix serve --stdio --hostname
127.0.0.1 --port 0, stdin open/read{url}, synthetic Basic opencode:SECRET.
Require health200/local and public catalogs expose primary rooth/enabled rooth/local;
title absent/disabled, provider count0 before client launch.

## Evidence/cleanup

Retain setup, exact argv/sanitized env, public HTTP, frames, spawn/frame/pre-quit/exit
milestones and failures; raw provider requests/streams private, public summaries/counts
and hashes. No credential/header values in public evidence. Preserve zero/extra counts
on failure; prefilled input without admission is failure. No invented CLI request trace.

Startup90s, first-chunk visible barrier10s, quit10s/server natural EOF10s. Ctrl-X thenq
normal exit0/no signal; fallback cleanup never success. On failure retain state before
cleanup and all missing outcomes. Pure AST of owned file allowed; coordinator executes
apps/tests/builds/Git, affected F/A01 regressions and canonical/static/audit/review gates.
Only write dedicated test directory. M0.03.h stays open if either functional case fails.

## v1.0.2 — Location activation before catalogs

Before plugin/agent/model reads, authenticate GET
/api/integration?location%5Bdirectory%5D=ENCODED_Q_CWD. This real public read waits
for plugin activation without creating a session/TUI/provider request; same-server
Location remains retained, no long-lived connection required. Require200 complete
JSON {location:{directory:ABS_Q_CWD,...},data:[...]}. Retain inventory, not unrelated
membership/order. Maximum5 attempts,10s each;200ms after valid503 only. First
valid200 ends retries; malformed/transport/unexpected-status/exhaustion fails setup.
Retain every attempt. Then GET /api/plugin with same location query:200
{location:{directory:ABS_Q_CWD,...},data:[{id:string,state:{status:string,...},...}]}.
Require opencode.config.agent and opencode.config.provider state.status active;
no plugin may have status failed. Then previous agent/model/title checks; provider
requests still0. If catalogs remain absent, report setup failure, not H01 behavior.
Preserve r1 unchanged: no TUI launched and no functional H01/H02 outcome observed.
Scenarios/stream/durable/count criteria remain unchanged.

## v1.0.3 — retryable activation 503

Retry only complete JSON OBJECT 503 with code service_starting or service_stopping.
Retain extra fields/headers. This lifecycle error is not a location/data envelope;
no readiness PID/version fields required. service_failed, unknown code, non-object
or malformed503 fails setup immediately. The same five-attempt/10s/200ms limits
apply. Successful200 still requires the integration location/data envelope.

## v1.0.4 — required model identity fields

SessionInfo and assistant model references must have providerID rooth and id local.
Additional variant:string is allowed, including default; validate its type when
present. Do not require exact equality to a two-key dictionary. No other scenario,
provider-count, streaming, durability or completion criteria change. Preserve prior
failed assertion/executed source; do not retroactively mark its producer passed.

## v1.1.0 — reference qualification and explicit Rust target delta

This supersedes acceptance interpretation, preserving both reference profiles and
their original results. ROOTH01 characterizes pinned bare Home faithfully: its
observed zero-admission/provider timeout/fallback is FUNCTIONAL FAILURE, never PASS.
ROOTH02/03 require corrected H02 positive streaming/durable/count qualification.
ROOTH04 requires truthful provenance/process outcomes/cleanup limitations.

ROOTH05 (new target requirement): current C TUI with verified Rust backend must pass
both existing public tests test_launcher_help_and_demo_with_real_pty and
test_tui_prompt_waits_for_agent_and_model_bootstrap. Ordinary bare --prompt must
automatically answer without Enter or implicit --session. Delayed genuine bootstrap
permits no premature admission/provider call; after release exactly one session
creation/admission/completion/provider request. Bind current entry/launcher/test
and verified Rust binary identities. No production edit indicated.

Coordinator executes these existing target tests. Target source ownership unchanged;
this public tester must not read/edit those target test sources. Their SIGTERM
cleanup proves functional startup, NOT normal target quit. Retain actual cleanup
method/external resource evidence. H02 supplies its own reference normal-exit proof;
H01 failure does not.

M0.03.h closure requires all of: H01 failure characterization, H02 positive proof,
both ROOTH05 target proofs, static/canonical checks, cleanup audit, final review.
Report these distinct categories, never aggregate all startup cases passed. Immutable
baseline bug is not changed. Parent M0.03/broader parity remain open.
