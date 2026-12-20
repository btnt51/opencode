# Rust migration foundation, bridge and experimental agent

Current status, 2026-11-07: **M1 bridge feasibility/readiness accepted**. See
`specs/rust-m1-closure.md` for evidence and the explicit sequencing refinement.
The accepted M0 declaration foundation supports this proof; full M0 behavioral/
performance baseline remains open and mandatory before M2 acceptance. No full
plugin parity, native/Workerd Rust runtime or complete V2 Rust Session Core is claimed.

This Rust 1.85 workspace embeds an inventory of baseline commit
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a` (V2 2.0.16, Bun 1.4.2).
The experimental M2A agent adds a small Rust-owned execution path; it does not
implement the complete V2 Session Core or claim full migration parity.


## Experimental retained TUI on Rust

The opt-in text-only adapter connects the existing production TUI to the native
Rust session/model path. Build from `rust/` with `cargo build --locked --offline
--release`, then from the repository root run:

```sh
bun --no-env-file rust/tools/tui-mvp.ts --demo --db /tmp/rust-tui-demo.sqlite --directory "$PWD"
```

The sidecar `<db>.tui.sqlite` stores UI projections; preserve it alongside the
native DB when reopening or copying this experimental profile.

The launcher accepts `--session ID` to reopen a session and `--prompt TEXT` to
submit through the retained TUI. `OPENCODE_RUST_BIN` can select another absolute
release binary. Demo mode uses a local streaming provider and needs no API key.
Live mode requires `--model MODEL_ID` and `OPENROUTER_API_KEY`; its default base URL
is OpenRouter. Use a fresh isolated database, never the installed service's DB.
The launcher attaches with explicit `--server` and does not replace that service.

The public PTY tests reconstruct the actual terminal viewport with pinned
`pyte`/`wcwidth` test dependencies. Install them separately from application runtime:

```sh
python3 -m pip install --target rust/target/tui-python-deps -r rust/e2e/fixtures/tui-mvp/requirements.txt
```

When running from `rust/`, include `e2e:target/tui-python-deps` in `PYTHONPATH`
and supply absolute `OPENCODE_RUST_BIN`, `OPENCODE_BUN`, `OPENCODE_BRIDGE_HOST`,
`OPENCODE_TUI_ENTRY`, and `OPENCODE_TUI_CWD`. Acceptance runs leave
`OPENCODE_TUI_TEST_ENTER` unset; that flag is only a manual-input diagnostic.

This slice supports text conversations. File editing, shell, MCP and other coding
actions remain unsupported. Usage/cost zero placeholders are not measured usage.
Pagination and recovery of UI projections across abrupt crashes remain incomplete.
Acceptance is tracked in [the TUI MVP plan](../specs/rust-mvp-tui.md); the presence
of this launcher alone does not establish that the TUI has passed verification.

## Experimental M2A agent

M2A provides a JSONL service with Rust HTTP/SSE orchestration, isolated SQLite and
a bundled JS `echo` tool using the existing legacy plugin bridge. The slice passed
33 public tests and 129 retained bridge/bootstrap tests; see [status](../specs/rust-m2a-status.md),
[public contract](../specs/rust-m2a-public-contract.md) and its
[v1.2 clarification](../specs/rust-m2a-public-addendum.md).

```sh
./target/release/opencode-rust agent \
  --db /absolute/path/to/new-agent.sqlite \
  --directory /absolute/path/to/project \
  --base-url http://127.0.0.1:8080/v1 \
  --model fixture \
  --bun /absolute/path/to/bun \
  --host /absolute/path/to/opencode/rust/bridge-host/main.ts
```

After `ready`, send JSONL requests, for example:

```json
{"id":1,"op":"session.create","sessionID":"demo"}
{"id":2,"op":"session.prompt","sessionID":"demo","itemID":"hello","text":"hello","resume":false}
{"id":3,"op":"session.history","sessionID":"demo"}
{"id":4,"op":"session.resume","sessionID":"demo"}
{"id":5,"op":"close"}
```

The URL must expose an OpenAI-compatible streaming chat endpoint. Provider
credentials are read only with `--allow-provider-env OPENROUTER_API_KEY`; this
binary does not load `.env`. Use a new isolated database, not V2 application
storage. One execution is supported at a time. Arbitrary tools/plugins and an
HTTP-facing server adapter are later migration work.

## Experimental M2B HTTP adapter

`serve` exposes the same agent commands through authenticated HTTP and live SSE.
M2B passed 23 public HTTP tests and 162 retained bridge/JSONL tests.
Set `OPENCODE_RUST_HTTP_TOKEN` to 32–128 ASCII letters, digits, `_` or `-`, then
use the same required arguments as `agent`, with optional `--port 0` (the default).
The server binds only `127.0.0.1` and prints a single ready record with its URL.
It ignores stdin and does not read `.env`. Keep provider credentials separate;
their existing explicit opt-in flag still applies.

Pass `--locations-config /absolute/path/locations.json` to serve multiple local
project directories. The manifest must include the existing directory selected
by `--directory`, which is the default for new Sessions. Each entry can override
the CLI values for `model`, `toolPolicy`, `permissionConfig` and `maxSteps`.

```json
{
  "version": 1,
  "locations": [
    {"directory": "/srv/project-a", "model": "model-a", "toolPolicy": "none"},
    {"directory": "/srv/project-b", "model": "model-b", "toolPolicy": "read",
     "permissionConfig": "/srv/config/project-b-permissions.json"}
  ]
}
```

Select a configured directory when creating a Session:

```json
{"id": 1, "op": "session.create", "sessionID": "demo-b", "location": {"directory": "/srv/project-b"}}
```

Prompt and resume use the saved Session ID. Reopening its database requires
the same default directory and an entry for every directory with a saved Session.
The manifest is supported by the native HTTP command adapter. Combining it
with `--tui-compat on` returns `INVALID_ARGUMENTS`.

For a text-only Responses WebSocket model, pass
`--model-transport openai-responses-ws --step-accounting logical --tool-policy none`
and set `--base-url` to the complete Responses endpoint (for example
`http://127.0.0.1:8080/v1/responses`). Each Session keeps its own connection and
continuation checkpoint while the server is running. An explicit stale-checkpoint
response before output triggers one full-context retry. A connection-limit
response also rotates the socket. The default model transport is HTTP.

Routes:

- `POST /experimental/m2/command`: an existing JSONL command object, one JSON reply.
- `GET /experimental/m2/events`: live SSE; consume `connected` before submitting work.

Both require `Authorization: Bearer <token>`. POST additionally requires
`Content-Type: application/json`. For example, replace `PORT` with the ready URL's
port and use the token already present in your shell environment:

```sh
curl -H "Authorization: Bearer $OPENCODE_RUST_HTTP_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"id":1,"op":"session.create","sessionID":"demo"}' \
  http://127.0.0.1:PORT/experimental/m2/command

curl -N -H "Authorization: Bearer $OPENCODE_RUST_HTTP_TOKEN" \
  http://127.0.0.1:PORT/experimental/m2/events
```

Disconnecting clients does not cancel admitted work; use `session.interrupt`.
`close` shuts down the server and its owned processes. SSE is live-only with no
replay; query history to reconcile missed events. Existing V2 `/api` clients are
not yet supported by this namespace. See [M2B status](../specs/rust-m2b-status.md)
and [contract](../specs/rust-m2b-public-contract.md) with its
[v1.1 addendum](../specs/rust-m2b-public-addendum.md) for limits and semantics.

## Foundation

M0 started without external Rust dependencies. M1c pins `serde_json =1.0.145`
for the Rust-owned callback/state protocol. On a fresh machine run
`cargo fetch --locked` from `rust/` before the offline Cargo commands below;
the lockfile fixes the dependency versions. The inventory/baseline commands
remain self-contained at runtime.

From the repository root, regenerate with `bun rust/tools/generate-inventory.ts`.
Use `bun rust/tools/generate-inventory.ts --check` to verify committed bytes.
The generator reads immutable Git blobs through argument-array subprocesses;
checkout edits do not affect its inputs. It needs Bun and the pinned Git tree,
not installed application dependencies, network access or application services.
It validates required input, writes a sibling temporary file, and atomically
renames it over the artifact; failed writes leave the previous artifact intact.

The inventory includes workspace manifests and exports, HTTP declarations (not
assembled OpenAPI), flat literal CLI command names, release targets, and Git blob
references for session, storage, plugin, security and check evidence. Dynamic HTTP
paths are explicitly unresolved. Dynamic CLI root naming is excluded from the
literal command list; its source location is retained. Shared location query
annotations are inspected from their pinned declaration. Evidence references are
navigation aids, not behavioral verification.

From `rust/`:

```sh
cargo check --workspace --all-targets --locked --offline
cargo build --release --workspace --locked --offline
./target/release/opencode-rust inventory
./target/release/opencode-rust baseline
```

The `inventory` and `baseline` commands need neither Git nor Bun at runtime.
`--help` lists commands; `--version` reports the foundation binary version.
Invalid invocation exits 2.

Historical M0 validation: generator output matches the independently constructed
public fixture byte for byte; offline Cargo check and release build succeeded.
After installing the Rust 1.85.1 formatting and Clippy components, the coordinator
reported passing `cargo fmt`, Clippy with `-D warnings`, and offline locked Cargo
test (zero unit tests). The independent tester reported six passing Python
black-box tests. The canonical root `bun run check` passes all 35 tasks.
The affected Core tests pass with 204 passed, 42 existing skips and zero failures.
Logs are `logs/bun-check-final.log` and `logs/bun-check-focused-final.log`.
Full M0 behavioral scenarios and benchmarks remain open. The artifact's pending
M1 list is the historical foundation checkpoint; current proof results are in
the closure report above. No product API or generated client changed here.

## M0K static CLI declarations

`bun --no-env-file rust/tools/generate-cli.ts` generates `rust/baseline.cli.json`
from nine immutable Git blobs at the pinned baseline. Add `--check` to compare
without writing, or `--output <path>` to select an existing parent directory.
The static declaration inventory records 45 commands, their direct child order,
121 local parameters and one global flag. Dynamic root naming and the pairing
URL transform remain explicitly unresolved; descriptions do not supply parser
defaults. No application entrypoint or handler executes during generation.

CLI runtime help and argument/error behavior remain unqualified. M0L is the
immediate next milestone: capture the unchanged pinned entrypoint under verified
isolated initialization before freezing runtime expectations. A reconstructed
parser or empty handlers cannot establish CLI parity. Full M0, M2, M3, plugin
and runtime obligations remain open.

## Experimental SDK plugin host

M1a adds a Rust process supervisor and a JSONL Bun host using the real
V2 Promise/Effect SDK. Session execution still uses the existing SDK/Core; this
does not establish a Rust Session engine or full plugin compatibility.

From `rust/`, after building the release binary:

```sh
./target/release/opencode-rust bridge \
  --bun "$HOME/.bun/bin/bun" \
  --host "$PWD/bridge-host/main.ts"
```

Both paths must be absolute. Send one JSON request per line, using an existing
temporary workspace and optional absolute plugin module paths:

```json
{"id":1,"op":"open","mode":"promise","directory":"/absolute/temporary/workspace","plugins":[]}
{"id":2,"op":"agents.list"}
{"id":3,"op":"close"}
```

The host acknowledges open after the supplied plugins have successfully
activated. It provides `agents.list` and `rpc.call`, routes console output to
stderr, and awaits successful SDK cleanup on close or EOF. An empty SDK need not
have default agents. See the [public contract](../specs/rust-m1a-public-contract.md)
and [fixture/dependency clarification](../specs/rust-m1a-clarifications.md).

The host uses a memory database, temporary HOME/XDG and empty SDK configuration;
model fetching, filesystem watchers and FFF are disabled. This is a trusted plugin
process, not an OS sandbox. Normal close/EOF handling does not qualify crash
recovery, forced parent termination or all child-process lifetime semantics.

Fixtures use real public plugin APIs. Test setup makes the pinned installed
Effect dependency available in the fixture's local `node_modules`; there is no
host-wide dependency override. From `rust/`:

```sh
OPENCODE_RUST_BIN="$PWD/target/release/opencode-rust" \
OPENCODE_BUN="$HOME/.bun/bin/bun" \
OPENCODE_BRIDGE_HOST="$PWD/bridge-host/main.ts" \
python3 -m unittest discover -s e2e -p 'test_*.py'
```

### V2 agent plugin checks (E6-A1)

The discovery command above skips the nested `agent-context` directory. Run this
additional suite from `rust/e2e/` when checking the agent context API.

```sh
python3 -m unittest discover -s tests/agent-context -p 'test_a*.py' -v
```

These checks use Python 3's standard `unittest` module, a release build of
`opencode-rust`, Bun and the TypeScript bridge host. Install the matching workspace
dependencies so the host can resolve `@opencode/sdk` and the test plugins can
resolve `@opencode/plugin`, `@opencode/schema` and `effect`.

The driver defaults to `rust/target/release/opencode-rust`, Bun on `PATH` and
`rust/bridge-host/main.ts`. Set `OPENCODE_RUST_BIN`, `OPENCODE_BUN` or
`OPENCODE_BRIDGE_HOST` in the test environment to override the corresponding path.
An invalid override fails setup.

Host typechecking runs separately because this directory is outside the Bun
workspace: run `bun typecheck` from `rust/bridge-host`. Rust fmt, check, clippy,
test and build run from `rust/`, with `--locked --offline` where applicable.

At the M1a checkpoint, remaining gates included broader AI resource/domain and Session-selected
instance qualification, host failure qualification, legacy plugin adapters and
embedded/Workerd qualification. Full M0 behavior inventory and benchmarks also
remain open. The new host does not call a provider or admit Session work during
the M1a qualification scenarios.

M1a validation: the independent full Python suite passed 16 tests, including the
M0 inventory cases, both plugin modes, public RPC, transform ordering,
reload/disposal, asynchronous cleanup, setup failures and JSONL validation.
Both API modes also verify console output on stderr. Scoped host typecheck
and Rust fmt/clippy/offline build passed. The activation fix was validated with
the same fixtures, without changing their expectations. Final M1a review passed;
the canonical Bun check also passes after correcting the Core test fixtures.

## Opt in live checks on free Zen models

Use `bun rust/e2e/zen-live-smoke.ts --rotate` from the repository root, or
`--model big-pickle` to select exactly one model without fallback.
The test environment must resolve the workspace's public `@opencode/ai` package;
this checkout uses an ignored package link under `rust/e2e/node_modules`.

Before inference, the runner fetches the current Zen catalog and requires zero
input/output prices and zero advertised cache prices. It uses synthetic prompts,
disables caching, and selects up to six distinct free models in lexical order.
Model-specific or unknown-scope quota failures advance to the next candidate;
shared quota, authentication, free-tier access restrictions, and unknown-scope
rate limits stop the run. The budget is eight sequential SDK calls and six
minutes overall, with at most 45 seconds per call. A model qualifies only when
its own streaming, tool-call and cancellation checks all pass. The runner never
executes a requested tool or selects a paid fallback. Live checks are opt in and
are not part of the ordinary test suite.

The first live run on 2026-11-05 used `big-pickle`: one request was rejected as
`QuotaExceeded`. Tool calling, cancellation and the secondary model were not run.
The result is blocked, not passed: see `logs/zen-live-report.json`. This is native
SDK baseline qualification, not proof of Rust generation handles or M1b completion.

The rotation run on 2026-11-05 made three SDK calls: `beam-free` and `big-pickle`
each returned `QuotaExceeded` (HTTP 429, unknown quota scope), so the runner
advanced. `crouton-alpha-free` returned `Authentication` (HTTP 403), stopping the
run. No model qualified; tool calling and cancellation remained untested.
See `logs/zen-live-rotation-report.json`; stderr was empty.

## Native Rust OpenRouter profile (M2C)

This profile exercises model HTTP/SSE execution in Rust and the real bundled JS
echo tool through the compatibility bridge. Supply absolute runtime paths in
`OPENCODE_RUST_BIN`, `OPENCODE_BUN` and `OPENCODE_BRIDGE_HOST`. From the repository
root, preview selection without loading credentials:

```sh
bun --no-env-file rust/tools/m2c-live.ts --plan
```

With the already configured key available, run the bounded native profile.
Env-file loading is an operator Bun option; neither Rust nor the harness
discovers dotenv files:

```sh
bun --env-file=.env rust/tools/m2c-live.ts --run
```

Fresh paid text/tool model selection uses the same catalog policy as the SDK
baseline below. The profile enables capped price routing, parameter support and
no provider fallback. It makes at most four native requests: stream 1, tool 2,
cancel 1, with 256 output tokens/request; it stops after any unsuccessful check.
Tool success requires actual `JS:M2C_TOOL_OK` output and persisted continuation.

Optional native `agent`/`serve` flags include `--max-steps 1..4` (default 4),
`--openrouter-price-cap PROMPT,COMPLETION` in USD/million tokens, and
`--tool-policy auto|none|echo-once` (default auto). The full profile disables
tools for text/cancellation, forces one echo for the tool check, then disables
further tools for its continuation. Defaults of ordinary native commands remain
unchanged.

`--run --stream-only` is a one-request diagnostic that deliberately retains the
autonomous tool policy. It reports an allowlisted native error code and a count
of completed tools, never text or arguments; it cannot establish qualification.

The report qualifies only successful default-endpoint runs as native OpenRouter
checks. Fixture runs never qualify; unknown final request counts are null rather
than guessed. `sdk_used:false` refers to model inference, while the existing JS
compatibility host still uses its SDK. Full M0 and full M2 gates remain open.
The 2026-11-08 real profile passed all three checks on `mistralai/mistral-nemo`
using four native requests.
See [M2C status](../specs/rust-m2c-status.md) and its linked contracts for evidence,
deadlines and limitations.

## OpenRouter SDK baseline checks

Set `OPENROUTER_API_KEY` in the process environment. The runner does not save the
key or change application configuration. Preview model selection without a key:

```sh
bun rust/e2e/openrouter-live-smoke.ts --plan
```

Run streaming, a synthetic tool call, and cancellation with the key available:

```sh
bun rust/e2e/openrouter-live-smoke.ts --run
```

Each invocation uses the [current OpenRouter catalog](https://openrouter.ai/api/v1/models).
It chooses the cheapest paid text model advertising `tools` and `tool_choice`,
ranking the sum of input and output token prices with equal weights. Ties use
output price, input price, then model ID. Free variants are excluded from this
profile. The preview reports prices per token and per million tokens.

Provider routing sorts by price, requires parameter support, disables fallback,
and caps token prices at the selected catalog rates and request fees at zero.
OpenRouter defines these [routing price caps](https://openrouter.ai/docs/guides/routing/provider-selection#max-price)
in dollars per million tokens. If no endpoint meets the caps, the check stops.
The profile has no application retries and makes at most three SDK calls with
512 output tokens each, a 45-second call deadline and a 180-second total deadline.
It never executes the synthetic tool. Missing keys block before network access;
live success still does not qualify Rust model handles or complete M1b.

The credentialed native-SDK run passed all three checks on
`mistralai/mistral-nemo` with three calls; see `logs/openrouter-live-report.json`.
This baseline is separate from the Rust-mediated handle/stream qualification.

## Experimental model handles and streaming

M1b adds Rust-mediated child pipes and Bun-owned model/stream handles. It uses
the public AI SDK directly, without admitting Session work or introducing a
Rust Session engine. Both Promise and Effect open modes expose the new protocol.
See the [public model bridge contract](../specs/rust-m1b-public-contract.md).

After open, use `model.create`, `stream.start`, `stream.cancel`, and
`model.release`. A stream acknowledges its ID before emitting numbered text,
tool-call, finish, and terminal records. Cancellation and close remain available
while generation runs. The bridge reports tool calls without executing them.
There are at most 64 model handles and one active stream per host.

Frames are limited to 1 MiB; projected streams to 8 MiB including LF and the
terminal event. Writes apply pipe backpressure. Request limits are 512 output
tokens and 45 seconds; cooperative cancellation/cleanup has a five-second bound.
Model settings cannot override the selected model, prompt, streaming mode, token
cap, or tool controls through reserved raw body fields.

Ordinary deterministic tests use a real loopback SSE provider and a synthetic
`fixture-key`, retaining the M0/M1a tests. Run the Python discovery command above.
For OpenRouter, explicitly pass `--allow-provider-env OPENROUTER_API_KEY` to the
Rust bridge. The default host continues to scrub provider credentials. The key
stays in the process environment, outside JSON protocol messages.

This is a single-host experimental bridge. It does not establish legacy-plugin,
embedded/Workerd, callback-reentry, Session execution, or crash-recovery parity.

Rust-mediated live qualification passed on `mistralai/mistral-nemo`: streaming,
tool calling and cancellation all passed with three SDK calls. The model handle
was released, SDK resources closed, and the child exited 0. Captured output did
not contain the credential; wrapper stderr was empty. The selected catalog rates
were $0.029 input and $0.03 output per million tokens. See
`logs/m1b-openrouter-live-report.json`; the coordinator recipe is retained at
`logs/m1b-openrouter-live.ts`. This qualifies the scoped M1b model path, not full
M1 compatibility or Rust Session execution.

Final independent Python discovery passed all 39 M0/M1a/M1b tests with no
failures; see `logs/m1b-e2e-final.log`. This includes loopback SSE text/tools,
cancellation/reuse/EOF, Promise/Effect mode, settings validation, frame/output
limits, slow readers, and actual synthetic-credential scrub/opt-in checks.
Host typecheck, Rust fmt/clippy/locked offline build and Cargo test passed; the
canonical root `bun run check` passed all 35 tasks. The focused near-boundary and
credential checks also passed independently (`logs/m1b-e2e-focused.log`).

## Experimental instances and Rust-owned callbacks

M1c adds explicit SDK-host instances and a Rust-owned ephemeral key/value service.
An unchanged public Promise or Effect plugin can await SDK operations and call
`ctx.rpc(state).put/get` while its outer RPC is pending. The transport reader
continues processing reverse replies during setup, RPC, cleanup and shutdown.
The [public instance contract](../specs/rust-m1c-public-contract.md) and
[fixture examples](../specs/rust-m1c-public-fixtures.md) describe the interface.

`instance.open` accepts the existing mode/directory/plugins fields and returns an
opaque instance handle. Instance-selected `rpc.call` and `agents.list` route to
that SDK context. `instance.reload` awaits cleanup, returns a fresh handle, and
retains Rust state/revisions; `instance.dispose` deletes state. Contexts and
registrations are isolated, while ordinary JavaScript module globals are shared.
The built-in service stays available while user cleanup and Effect finalizers run.

The service `opencode.bridge.state` supports get/put with an instance-wide write
revision and per-key read revision. Limits are four instances, 64 keys per
instance, 128 UTF-8 bytes per key, and 1 MiB of serialized values per instance.
It is not durable PluginStorage or Session state.

Legacy default-host envelopes retain FIFO order, including pipelined open/RPC/
close and EOF. Explicit ordinary requests use busy-on-contention; reload/dispose
cancel only their targeted RPC. Close/EOF drains prior legacy work and awaits
in-flight lifecycle operations. Pending legacy input is bounded to 32 frames and
8 MiB; overflow terminates nonzero. RPC timeout is configurable up to 45 seconds
(default 5); construction is limited to 60 seconds plus a separate five-second
cleanup bound. Late completions cannot emit duplicate replies.

Model/stream operations remain on the default host and reject instance selection.
The M1b frame, stream and credential rules remain. This increment does not claim
Rust Session Core, durable storage, Session-metadata placement, legacy adapters,
embedded/Workerd or complete M1 compatibility.

M1c qualification passed all 60 tests on the final frozen binary: 39 retained
M0/M1a/M1b tests and 21 new callback/lifecycle tests, executed in separate
processes. The new tests include actual 60-second construction timeout cleanup,
continued usability of another instance, absence of late activation,
uncooperative RPC/finalizer termination, concurrent shutdown, FIFO/EOF and both
queue-overflow occupancy modes. See `logs/m1c-e2e-report.json` and the suite logs
it references. Host typecheck, locked offline Rust checks/build, formatting,
Clippy and Cargo test passed; root `bun run check` passed 35/35 tasks.

The OpenRouter model-path regression also passed stream/tool/cancel with three
calls to `mistralai/mistral-nemo`, child exit0 and no detected credential exposure
(`logs/m1c-openrouter-live-report.json`). This live run preceded only the final
blank-line compatibility fix; final offline suites cover the corrected binary.
M1c qualifies this scoped instance/callback bridge, not the remaining M1 gates.

### M1d: legacy custom-tool bridge

Explicit `mode: "legacy"` on `open` or `instance.open` loads absolute-path
legacy factories through the local `@opencode-ai/plugin` compatibility package.
This increment supports `tool`, Zod argument parsing, tool context metadata,
cooperative cancellation, and awaited `dispose`. The public RPC service
`opencode.bridge.legacyTools` lists and executes registered tools through the
real V2 tool registry. Public tool names retain punctuation and length.

The prototype requires normal package resolution for `rust/legacy-plugin` and
its pinned Zod 4.1.8 dependency. The qualification fixtures use local package
links; published installation is a later deliverable. See
`specs/rust-m1d-tester-brief.md` for the supported public contract and
`specs/rust-m1d-public-fixtures.md` for representative unchanged plugin source.

Legacy client/auth/shell APIs, before/after hooks, attachments, permission asks,
and full legacy plugin compatibility remain outside this increment. No provider
calls are needed for its tool/lifecycle qualification.

M1d qualification passed 86 tests: 60 retained and 26 legacy cases, with actual
suite logs in `logs/m1d-e2e-report.json`. After strengthening the successful-close
ordering assertion, that affected case passed again (1 test, 8.767 seconds).
The frozen representative plugin also typechecks unchanged through normal
package resolution. Host/package typechecks, locked offline Rust checks and
release build, and root `bun run check` (35/35 tasks) passed. Final affected
read-only review passed. This increment made no provider calls.

### M1e: legacy tool execution hooks

The adapter accepts `tool.execute.before` and `tool.execute.after`, including
hook-only plugins. Hooks run in factory-list order around an owned legacy tool's
registered executor. Before hooks share an output container, but replacing its
`args` field affects subsequent hooks only: execution keeps the original object,
matching the old caller. Zod parses that original object after before hooks;
after hooks receive the original fields rather than the parsed copy.

After hooks can change output, title and metadata. Invalid output fails at the
hook that produces it. Cancellation during a pending hook prevents subsequent
execution stages. See `specs/rust-m1e-tester-brief.md` for exact semantics.
These hooks cover owned legacy tools; built-in/V2 tool hooks, Session/global
hook dispatch and the old server-bound client API remain separate work.

Final M1e qualification passed 110 tests: all 86 retained tests and 24 new hook
tests, in separate processes against the corrected host. See
`logs/m1e-e2e-report.json` and its actual suite logs. Cancellation now reaches
pending legacy hooks rather than merely cancelling the RPC response; the tests
verify that later stages stay unstarted and a fresh invocation remains usable.
Host/package and frozen public-fixture typechecks, formatting/lint, offline Rust
checks/build and root `bun run check` (35/35 cached tasks) passed. Final affected
read-only review passed. No provider calls or new dependencies were used.

### M1f: supervisor failure and lifetime

Unexpected child loss produces a sanitized HOST_FAILED and a nonzero supervisor
exit, without replay or restart. Malformed child output is rejected with
HOST_PROTOCOL_ERROR; valid reply/event shapes allow extra fields. Existing frame
limits remain. Pipe writers cannot strand direct-child cleanup.

On Linux, SIGINT/SIGTERM terminate and reap the owned host; SIGKILL of only the
supervisor leaves that direct host nonrunning through pre-exec parent-death
configuration. Forced parent death cannot promise reaping or plugin finalizers.
Protocol close/EOF retain graceful constructor/drain/dispose ordering, including
constructors longer than five seconds. Arbitrary plugin descendants remain
outside supervisor ownership; no non-Linux forced-death behavior is qualified.

Final qualification passed 124 tests (110 retained + 14 new), with actual logs in
`logs/m1f-e2e-report.json`. Affected review passed. Rust locked offline checks,
release build and host typecheck passed; no new dependencies/provider calls.

### Reproducible readiness setup

After the repository's frozen Bun install, run from the repository root:

```sh
bun --no-env-file rust/tools/bootstrap.ts
bun --no-env-file rust/tools/bootstrap.ts --check
```

Bootstrap creates only the five declared development dependency links, using
relative targets for new links. It preflights conflicts/prerequisites before
changes; check mode is read-only. Rust is pinned to 1.85.1 with rustfmt/Clippy.
`.github/workflows/rust.yml` wires locked/offline Rust checks, host/tool checks,
the complete bridge/bootstrap/baseline suites and real TUI/capture proofs. The
workflow has been locally checked; no remote CI execution is claimed.

The unchanged valid TUI fixture renders through the production application at
widths 44 and 100, exercises F6 and palette selection, and awaits cleanup exactly
once. The old invalid named-export fixture is archived with its original bytes
and is not counted as compatibility proof. See `logs/m1g-report.json`.
Node graph probes preserve their original scripts and assertions; regular-file
capture fixes the Bun/Node test transport. All 69 retained tests and six capture
cases pass under Bun 1.4.2/Node 24.21.0 (`logs/m1h-report.json`).

### Behavioral traceability and measurements

```sh
bun --no-env-file rust/tools/generate-behavior.ts --check
bun --no-env-file rust/tools/generate-behavior.ts --stdout
```

`baseline.behavior.json` enumerates pinned public Context methods, data types,
editors and registration lifecycles alongside declaration inventory. It records
owners, evidence and unresolved semantics. It does not automatically qualify a
feature because a declaration or a test reference exists. M1 proof reports are
separate evidence; zero qualified rows in this registry is not a statement that
no bridge tests have run. Full M0 behavioral acceptance remains open.

`benchmark-baseline.ts` measures fresh TS/Rust CLI version processes and public
SDK/bridge create-list-close operations with isolated state and no models or
Sessions. Absolute Bun, Rust binary and host paths are required. Actual three-
sample output is `logs/m0b-measured-final.json`; concurrency and scope limitations
are recorded there. These are basic startup measurements, not a speedup claim
or Rust Session Core qualification.

### HTTP declaration reconciliation (M0C)

`bun --no-env-file rust/tools/reconcile-http.ts --check` verifies
`baseline.http.json` against immutable baseline OpenAPI and audit blobs.
`--stdout` prints the deterministic report; `--output /absolute/path` selects a
write/check destination. The audit header's 139 is historical: its 140 table rows
contain 136 routes and four removed placeholders. OpenAPI has 136 operations on
113 paths, but only 134 exact method/path/operation-ID tuples match. OpenAPI-only
entries are fs write and location reload; audit-only entries are GET/PATCH config
preferences. Equal counts do not establish parity. This does not qualify assembled
server routes, live behavior, consumers or Rust implementation; full M0 stays open.

### Assembled HTTP baseline probe (M0D)

`bun --no-env-file rust/tools/probe-http-runtime.ts --run` builds the actual
TypeScript fetch application in isolated temporary state without a TCP listener
or provider requests. It compares runtime-served OpenAPI tuples with the pinned
baseline and probes route authorization, info, unknown routes and event SSE.
The unknown-route control distinguishes route authorization from a global auth
guard. The report does not qualify domain semantics, websocket upgrades, consumers
or Rust parity; full M0 remains open.

### Durable inbox admission (M2E)

The native JSONL agent and experimental HTTP command endpoint additionally accept
`session.enqueue` with sessionID/itemID/text to durably admit work without running
it, even while execution is active. `session.inbox.cancel` with sessionID/itemID
cancels pending work. Cancelled item IDs remain idempotent; delivered/active items
cannot be cancelled. History inbox order survives restart. Explicit resume delivers
one oldest item; automatic draining, steers and parallel execution remain open.
Pending capacity is 32 items and 262144 UTF-8 text bytes per session. Resume
checks the existing 512KiB history limit before delivery; rejection preserves the
queue. Existing prompt behavior and isolated v1 databases remain compatible.

### Automatic FIFO drain (M2F)

`session.drain` with `sessionID` and optional `maxItems` (integer 1–32, default
32) executes FIFO inbox work without another command between items. It stops
on the first execution failure, interrupt, history limit, shutdown, empty queue
or delivery budget. It emits correlated `drain.started`/`drain.stopped` events.
Enqueue and pending cancellation remain available during execution. By default,
drains are not resumed automatically after restart; M3A adds explicit managed recovery.
Existing one-item `session.resume` behavior is preserved. Steering, concurrent
sessions, V2 wire parity and full M0/M2 qualification remain open.

### Native steering (M2G)

`session.steer` admits text and wakes an idle target or joins the same active
execution. `session.inbox.update` changes pending `delivery` between `queue` and
`steer`; `session.inbox.list` exposes pending modes in admission order. At safe
model-step boundaries, the entire pending steer batch is promoted atomically
after the complete assistant/tool result span. Queues remain parked mid-execution.
A promoted batch resets the step allowance once; physical request counts keep
increasing and echo-once remains first-request-only. Each execution admits at
most 32 user promotions including its initial delivery, hence at most 128
physical requests at max-steps4. History/output/tool limits remain in force.
Drain budgets still count execution starts. Failure/user interruption and default
restart do not automatically wake retained steers. This does not qualify full V2 control
semantics, parallel sessions or full M0/M2 acceptance.

### Opt-in parallel sessions (M2H)

Agent and serve accept `--max-active-sessions N` (N: 1–8, default 1). Distinct
sessions can make progress concurrently; each session owns at most one execution.
An active drain reserves its session's capacity between item executions. At
capacity, new starts return BUSY without writes; enqueue remains admit-only,
and existing same-session steering can join its execution. Slot release does not
automatically wake unowned pending work. JS tool calls stay serialized through
the shared compatibility bridge. Interrupt is session-scoped; close, EOF and
signals stop all owned work. This preserves the experimental default lane, not
full V2 joining/coalesced wake or wire parity.

### Managed restart recovery (M3A)

Agent and serve accept `--restart-recovery off|managed` (default `off`) and
`--recovery-max-attempts N` (1–10, default 10). Managed startup resumes claimed
work after readiness, including active roots and remaining owned drain work.
Physical request counts, step allowances, promotion/output limits and drain
budgets survive shutdown or process death. Completed assistant/tool spans are
retained; uncommitted effects can repeat. Recovery is at-least-once.

Each selected recovery increments a durable attempt before it starts. Exhaustion
stops that claim with `RECOVERY_EXHAUSTED`. Completion, failure and user interrupt
release ownership; shutdown preserves it. Waiting recoveries reserve their
sessions and run within `--max-active-sessions`. SQLite exclusive ownership
prevents a second process from recovering the same profile.

Reopening with `off` relinquishes recovery without provider calls. Legacy profiles
without recovery records remain inert. In managed mode with outstanding claims, changing model,
base URL, max-steps or tool-policy fails with `RECOVERY_CONFIG_MISMATCH`; restore
the original values to recover. Timeout, parallelism and recovery-attempt limit
may change. Use isolated experimental profiles. Full V2 recovery, jobs/children,
same-session joining and coalesced wake remain open. See the
[public M3A contract](../specs/rust-m3a-tester-brief.md).

### Logical Steps and pre-output retries (M3B)

Agent and serve accept `--step-accounting physical|logical`. Physical accounting
is the default and preserves the earlier native protocol behavior. Logical
accounting distinguishes a model-visible Step from its Physical Attempts:
eligible failures before output retry within the same Step and allowance.
`lastExecution` and `execution.completed` expose `physicalAttempts` in this mode;
`attempt.started` and `retry.scheduled` describe attempts and persisted waits.

The classifier follows the supported V2 HTTP/stream code, message and header
rules. A Step permits at most eleven Physical Attempts. Retry deadlines survive
managed restart; interruption cancels a scheduled attempt. Model output closes
generic retry eligibility, while caller deadlines and unsupported protocol/tool
failures remain terminal. Redirect responses are never followed or retried.

The last allowed Step disables tools and includes the temporary baseline
assistant constraint, including across retries. The constraint is request-only.
Committed spans and steering remain safe-boundary operations. The Bun plugin
bridge is retained. Existing M3A claims remain physical; changing their managed
accounting policy is rejected, while an explicit off reopen can abandon them.

The exact classifier, timing, limits and compatibility contract is in the
[M3B public specification](../specs/rust-m3b-public-contract.md). Qualification
is tracked in [M3B status](../specs/rust-m3b-status.md). Continuation/compaction,
plugin retry decisions, SDK-only error shapes and full migration parity remain
open.


### Shared Session execution coordinator (M3C, experimental contract accepted)

The current candidate uses one shared Rust coordinator for native Session periods
and the exported `opencode_rust::session_execution` callback API. Runs join the
same Session's period through cleanup and settlement. Wakes coalesce, with input
scope taking priority over steer scope; distinct Sessions may execute concurrently.

This experimental revision uses JSONL `m2a/2` and HTTP/SSE `m2b/2`. `session.resume`
now waits for settlement and may consume eligible queued input until idle.
`session.prompt` admits steering input by default; `resume:false` admits it without
a wake. `session.enqueue` remains inert queued admission. `session.interrupt`
returns `{interrupted:boolean}` and accepts optional `awaitSettlement` and `resume`.
The earlier one-item resume description above describes the historical checkpoint.
See the [current public contract](../specs/rust-m3c-public-contract.md) for complete
command, observer, capacity and recovery rules.

HTTP SSE has no replay. Use JSONL output captured from process creation when
checking automatic startup recovery events. Tests use opaque qualified legacy
profiles and synthetic local providers; they require no API keys or old producer
binary. Run from `rust/` with the operation paths configured as above:

```sh
cargo test --locked --offline -p opencode-rust --test m3c_coordinator
PYTHONPATH=e2e python3 -m unittest -v test_m3c_execution
```

The generic coordinator, native adapters and retained suites passed independent
review and frozen qualification: 364 Python tests, 16 Rust callback tests and
8 TUI/Node proofs, plus required Rust/Bun checks. Consult
[M3C status](../specs/rust-m3c-status.md). This does not complete the Rust migration
or establish full plugin, provider, client or V2 behavior parity.

### Logical-Step continuation and retry plugins (M3D candidate)

This branch contains an unqualified M3D candidate. In logical accounting, a
recoverable interrupted response can preserve its failed assistant span and
settled tool results, then continue in a new assistant span within the same
logical Step. Scheduled retries share their allowance with continuation;
pending retry decisions and their selected fallback delay survive restart.

To select V2 retry plugins, supply repeated `--plugin /absolute/plugin.ts` with
`--plugin-mode promise` or `--plugin-mode effect`. A Session may override those
defaults through the optional `plugins` field of `session.create`. Without these
flags the legacy selection remains. This is scoped `session.retry` compatibility,
not full V2 plugin-domain parity.

The JSONL/HTTP versions remain `m2a/2` and `m2b/2`. See the
[public contract](../specs/rust-m3d-public-contract.md) for history additions,
decision replay, hook cancellation and exact retry-budget rules. Native Chat
does not gain Responses/WebSocket metadata or a compaction strategy from this
candidate. [M3D status](../specs/rust-m3d-status.md) records the outstanding
compilation, tests and independent review.

After provisioning this worktree and lifting the M3C qualification freeze, run
from `rust/`:

```sh
cargo test --locked --offline -p opencode-rust --test m3d_step
PYTHONPATH=e2e python3 -m unittest -v test_m3d_recovery
```

### Provider and media declarations (M0J)

`baseline.provider-media.json` inventories the 43 provider namespace facades and
23 media protocol declarations in immutable baseline Git commit
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. It records default route declarations,
dynamic fields, immutable blob references, and Fal queue helper lineage. It does
not qualify request encoding, decoding, authentication, polling, streaming,
cancellation, or model-specific behavior. Provider wildcard subpaths and the
CLI command hierarchy remain open M0 work.

From the repository root, regenerate or check the canonical artifact with:

```sh
bun --no-env-file rust/tools/generate-provider-media.ts
bun --no-env-file rust/tools/generate-provider-media.ts --check
```

`--output <path>` selects an existing parent directory; relative output paths use
the invocation directory. Extraction reads immutable Git blobs without loading
application modules, configuration, credentials, or providers. The existing
954-entry inventory and its 4773 unresolved entries are separate and unchanged.
Current AI/Core/Plugin ownership maps to Rust AI and the Bun SDK adapter at M5;
scenario evidence, runtime qualification, and full M0 completion remain open.

### Isolated reference CLI capture (M0L phase 1)

`tools/probe-cli-runtime.ts` verifies the pinned source tree and captures help
and invalid-argument observations from its unchanged CLI entrypoint. This Linux
profile requires Bun, Python 3, `unshare` and `bwrap`. It preserves the HOME string
and UID while providing private writable state, a verified read-only source
projection and separate dependency mounts. Every capture gets fresh state.
Twelve harmless controls must pass before application execution. Only application
cases receive the verified official CLI configs and a read-only dependency alias
in their private cwd; control processes receive neither the configs nor preload.

From the repository root, with an existing provisioned baseline checkout:

```sh
OPENCODE_M0L_BASELINE_ROOT=/absolute/baseline bun --no-env-file rust/tools/probe-cli-runtime.ts --preflight
OPENCODE_M0L_BASELINE_ROOT=/absolute/baseline bun --no-env-file rust/tools/probe-cli-runtime.ts --run
```

The commands emit a JSON report to stdout. `--run` repeats the gate and captures
exactly 28 cases with bounded output, deadlines and descendant cleanup. No model
credentials are supplied to child processes. Every phase-1 CLI outcome is
`unproven`; raw capture completion does not establish parser, handler or Rust
parity. See the [public contract](../specs/rust-m0l-public-contract.md).

Phase-2 checks compare all 28 observed results with independent public help and
validation criteria. The qualification report embeds the original observation as
input evidence; expectations remain in a separate portable fixture. To replay the
checks without executing the CLI, run from `rust/`:

```sh
python3 - <<'PY'
import json
import os
from pathlib import Path
import subprocess
import tempfile

observation = json.loads(Path("../specs/rust-m0l-phase2-qualification.json").read_text())["capture_observation"]
with tempfile.TemporaryDirectory(prefix="m0l-replay-") as directory:
    report = Path(directory) / "capture.json"
    report.write_text(json.dumps(observation, ensure_ascii=False, indent=2) + "\n")
    env = os.environ | {"PYTHONPATH": "e2e", "OPENCODE_M0L_PHASE2_REPORT": str(report)}
    raise SystemExit(subprocess.call(["python3", "-B", "-m", "unittest", "-v", "test_m0l_cli_adjudication"], env=env))
PY
```

This replays the recorded reference profile. It does not establish native Rust
CLI behavior, valid handler behavior, or full CLI and platform parity. Separate
`--days -1` exercises the lexer; it does not test the days schema predicate.

The M0-R1 CLI checkpoint extends the reference corpus to all 45 canonical command
help paths and the `update` alias, with 121 local parameters and 23 additional
invalid invocations. It preserves the original 28-case observation separately.
The qualification status and remaining obligations are recorded in
[the checkpoint status](../specs/rust-m0r1-cli-status.md).

To replay the embedded observations without application capture, set
`OPENCODE_BUN` to an absolute Bun executable and run from `rust/`:

```sh
python3 - <<'PY'
import json
import os
from pathlib import Path
import subprocess
import tempfile

qualification = json.loads(Path("../specs/rust-m0r1-cli-qualification.json").read_text())
accepted = json.loads(Path("../specs/rust-m0l-phase2-qualification.json").read_text())
with tempfile.TemporaryDirectory(prefix="m0r1-replay-") as directory:
    reports = {
        "OPENCODE_M0R1_CLI_REPORT": qualification["capture_observation"],
        "OPENCODE_M0R1_CLI_PREFLIGHT_REPORT": qualification["preflight_observation"],
        "OPENCODE_M0R1_CLI_ACCEPTED_REPORT": accepted["capture_observation"],
    }
    env = os.environ | {
        "PYTHONPATH": "e2e",
        "OPENCODE_REPO": str(Path("..").resolve()),
        "OPENCODE_BUN": os.environ["OPENCODE_BUN"],
        "OPENCODE_M0R1_CLI_ALLOW_PREFLIGHT": "1",
    }
    for name, observation in reports.items():
        report = Path(directory) / (name + ".json")
        report.write_text(json.dumps(observation, ensure_ascii=False, indent=2) + "\n")
        env[name] = str(report)
    raise SystemExit(subprocess.call(["python3", "-B", "-m", "unittest", "-v", "test_m0r1_cli_coverage"], env=env))
PY
```

This replays reference help and rejection behavior. The negative controller tests
also invoke its public CLI with invalid arguments/configuration; they never start
an application capture. It does not qualify valid handlers, configuration/default
behavior, other platforms, native Rust CLI behavior, or full M0.

The CLI state checkpoint records 78 local service-configuration/path scenarios
and 117 separate CLI processes. It includes persistent configuration bytes/modes,
registration absence, database-path precedence and cleanup observations. See its
[status](../specs/rust-m0r1-state-status.md) for the exact qualification boundary.

Replay its embedded observations from `rust/e2e/` with `OPENCODE_BUN` set to an
absolute executable. This replays the recorded local profile, including HOME;
it does not run a new application capture:

```sh
python3 - <<'PY'
import json
import os
from pathlib import Path
import subprocess
import tempfile

qualification = json.loads(Path("../../specs/rust-m0r1-state-qualification.json").read_text())
assert os.environ["HOME"] == qualification["profile"]["preserved_home"], "Replay requires the recorded HOME context"
with tempfile.TemporaryDirectory(prefix="m0r1-state-replay-") as directory:
    env = os.environ | {
        "OPENCODE_REPO": str(Path("../..").resolve()),
        "OPENCODE_BUN": os.environ["OPENCODE_BUN"],
        "OPENCODE_M0R1_STATE_ALLOW_PREFLIGHT": "1",
    }
    for name, key in (
        ("OPENCODE_M0R1_STATE_REPORT", "capture_observation"),
        ("OPENCODE_M0R1_STATE_PREFLIGHT_REPORT", "preflight_observation"),
    ):
        path = Path(directory) / (name + ".json")
        path.write_text(json.dumps(qualification[key], ensure_ascii=False, indent=2) + "\n")
        env[name] = str(path)
    raise SystemExit(subprocess.call([
        "python3", "-B", "-m", "unittest", "discover", "-v",
        "-s", "tests/cli-state", "-p", "test_*.py",
    ], env=env))
PY
```

Negative controller-interface tests invoke only invalid argument/configuration
paths. Service lifecycle, other CLI domains/platforms and native Rust parity
remain separate work.
