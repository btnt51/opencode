# IMPLEMENTATION BRIEF v1.1.0 — M0.03.h

**ROOTH01:** bare --prompt automatically admits input and produces streamed answer.
**ROOTH02:** existing-session --prompt does the same.
**ROOTH03:** visible partial stream, durable messages, accurate provider counts.
**ROOTH04:** retain failures/runtime identity and normal cleanup.

## Finite independent profiles

H01: fresh client/server/DB; P --server U --prompt ROOTH_HOME_INPUT; no seeded session.
H02: separate fresh profile; POST /api/session creates title ROOTH_PROMPT, agent rooth,
model {providerID:rooth,id:local}, location Q/cwd; use returned ID with
P --server U --session ID --prompt ROOTH_SESSION_INPUT.

Both use [shared public fixture](fixtures/rust-m0r1-root-tui-h/provider-contract.md).

## Technical context

Pinned Home can consume its one-shot attempt before catalog readiness, with no
retry; existing-session route waits for synchronized session/catalog/agent/model.
No honest public barrier eliminates cold client ordering without changing the path.
Capture H01 early. Prefilled input without admission/provider request is functional
failure/reference limitation. Retain frame, catalogs, sessions/inbox/history and count.
No manual Enter, façade, auto retry or baseline change. H02 cannot substitute for
ROOTH01 or close the whole child if H01 fails.

Explicit config disables title agent/automatic compaction and sets primary steps1.
A successful profile requires exactly one local completion request, one admitted
user and one completed assistant answer; no ordinary auto-title coverage claimed.

## Runtime/public boundaries

No production edits. Tester owns C/rust/e2e/tests/cli-root-tui/**. Reuse source-dev,
PTY, genuine stdio-server and evidence helpers. Pinned B/exact runtime configs,
preload/B/packages/cli/node_modules, actual HOME/owned app/config/XDG/temp/cwd,
disabled updates/model catalog fetch. Synthetic local credentials only.

Per profile install runtime/config before source status/version; then authenticate
health and public agent/model catalogs, confirm fixture provider count0. Server-side
catalog reads do not remove cold client initialization race.

After first SSE chunk flush, partial STREAM_FIRST must be visible before fixture
barrier release; only then complete, require STREAM_FIRST STREAM_LAST visibly and
in durable messages; inbox/active empty. No keyboard submission.

## Checks/evidence

Required H01/H02; affected F/A01 regression only if corresponding helpers/accounting
change; reuse unchanged accepted evidence. AST/diff, canonical Bun, cleanup audit,
final review. Startup90s, streaming barrier10s, normal quit10s, natural server stdin-EOF10s.
Client/server exit0/no signal; fallback never acceptance. Preserve failures/partial
setup, private streams, actual provider requests/timestamps and public state.
Whole M0.03.h remains open if either functional case fails; parent M0.03 open.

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
