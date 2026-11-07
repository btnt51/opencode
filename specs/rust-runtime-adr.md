# Runtime decision record — M1

Status: architecture selected; native and Workerd Rust prototypes are NOT yet
qualified. The existing TS embedded/Workerd hosts remain supported components.
Their deletion is blocked by M6-EMBED-01 and M6-WORKERD-01.

## Desktop/server plugin host

Use the existing Bun 1.4.2 runtime for JS/TS plugins, Solid/OpenTUI TUI and AI SDK
objects. The experimental `opencode-rust bridge` owns the direct host process.
JSONL carries bounded data and generation-scoped resource handles; callbacks,
functions and streams execute in JS. Protocol close/EOF await cleanup, while
Linux process signals abort. This is a trusted plugin runtime, not an OS sandbox.
Arbitrary plugin-spawned descendants require M4 process/security ownership.
Cooperative Promise cancellation/cleanup proofs do not establish CPU quotas or
safe execution of arbitrary CPU-bound JS loops. External signal paths are
qualified separately; hard execution isolation remains a process/security gate.

## Native embedding

Build the future Rust Core as a library with an explicit C ABI and a Node-API
wrapper, rather than replacing same-process SDK calls with subprocess/HTTP.
The ABI must define ownership of buffers, generation handles, cancellation,
events and asynchronous close. JS callback references stay alive through their
registered scope and execute on the JS thread. Rust/DB locks must not be held
while callbacks await JS work. Synchronous editors remain synchronous JS
computations with explicit commit boundaries.

This selects an investigation/implementation boundary, not a shipped ABI or a
claim of Bun Node-API compatibility. Before M6 acceptance, a native prototype
must run unchanged Promise/Effect embedding clients, reentrant callbacks,
scope replacement/finalizers, cancellation and environment teardown, on each
supported runtime/platform. Buffer/error identity and callback lifetime need
tests, not merely a successful library load. Experimental bun:ffi is not the
production compatibility commitment.

## Workerd

Target a Wasm-compatible Core with JS capability adapters for storage, fetch,
clock and randomness. Durable Object SQL/transaction capabilities replace a
local-filesystem SQLite backend. Keep Promise/Effect exports, selected-instance
callbacks and in-isolate fetch transport. No local Bun subprocess or implicit
remote HTTP facade may stand in for same-process semantics.

The current implementation in packages/sdk/src/workerd.ts and
packages/sdk/src/effect/workerd.ts composes the TS application graph through
packages/sdk/src/internal/workerd.ts and injected ServerWorkerd replacements.
Keep this path until a packed Rust/Wasm artifact passes loading, DO storage,
eviction/restart claims, prompt admission, callbacks and cancellation tests.
Neither Wasm compilation nor Rust/TS Session parity has been established here.

## Toolchain and distribution

The prototype pins Rust 1.85.1, Cargo MSRV 1.85, edition2021, serde_json1.0.145
and Bun1.4.2. Linux is the measured process-supervision target. A Linux CI lane
builds/checks the bridge; remote CI success is a separate observation. Keep the
experimental binary name opencode-rust until M8 explicitly switches installed
entrypoints. Do not shadow the existing opencode service or use its product DB.

M8 must bundle/resolve the Bun runtime, compatibility package, TUI/assets and
native dependencies using relocatable installation paths. Current local package
links are development/test bootstrap, not an installable distribution.

## Downstream acceptance blockers

| ID | Required evidence |
| --- | --- |
| M3-INSTANCE-01 | Session-selected placement and Location-scoped execution |
| M4-PROCESS-01 | Owned tools/background jobs, descendants and sandbox policy |
| M5-DOMAINS-01 | Broader domains, provider/media/auth and old client APIs |
| M6-EMBED-01 | Native unchanged embedding and asynchronous environment teardown |
| M6-WORKERD-01 | Packed Rust/Wasm plus Durable Object storage/recovery |
| M6-TUI-01 | Retained TUI connected to actual Rust HTTP/SSE/RPC server |
| M8-DIST-01 | Installed artifacts, upgrades and platform runtime qualification |

These are tracked obligations, not removed features. M1 architecture/proof
evidence does not close them or the full M0 behavioral/performance baseline.
