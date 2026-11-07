# Implementation brief M2A v1.2

Apply the analyst-approved [v1.2 addendum](rust-m2a-public-addendum.md) over the v1.1 public contract. Production changes must satisfy all clarified size, retry, pre-READY close and fail-closed storage requirements.

Implement M2A-01 through M2A-08 in [public contract](rust-m2a-public-contract.md), which is normative. Rust owns provider HTTP/SSE, execution orchestration and isolated SQLite. No TS SessionRunner or provider generation through Bun.

Production ownership: rust/cli/**, rust/bridge-host/**, rust/Cargo.toml, rust/Cargo.lock, rust/.cargo/config.toml. Coordinator owns orchestration-only .github/workflows/rust.yml wiring for the public M2A suite; implementer role excludes test configuration. Do not edit tests/briefs or other writers' work. Preserve existing M1 interfaces and scoped tests. No TS Protocol/generated client changes.

Bundle rust/bridge-host/m2a-plugin.ts resolved beside supplied host. Import tool from ../legacy-plugin/tool; default async factory returns tool.echo with description Echo transformed text, args text:tool.schema.string(), execute returns args.text; tool.execute.before validates string output.args.text then prefixes JS:. Bare string JS schema deliberately permits 4099-byte transformed result. Use actual existing legacy registry executor through owned Rust bridge. No new bootstrap links.

Exact dependency candidates verified metadata: Tokio =1.54.1 (MSRV1.85), reqwest =0.12.28 (MSRV1.64; default-features false, rustls/json), rusqlite =0.34.0 bundled. Actual locked graph must compile Rust1.85.1; resolver.incompatible-rust-versions=fallback config permitted. Dependencies/network fetch may require escalation after known sandbox DNS failure.

Preserve Linux parent-death child ownership. configure_child currently installs AtomicBool SIGINT/SIGTERM handlers; avoid handler conflict. Spawn from stable main/current-thread runtime, not transient blocking thread. Tokio blocking stdin can prevent runtime drop after close with stdin still open: use cancellable actor plumbing/dedicated threads or explicit bounded runtime shutdown. Never hold DB mutex through HTTP/tool await. Keep control/history responsive. Commit tool-call/result pair only after successful tool; discard incomplete span on interrupt. Reconcile cancelled bridge RPC replies. Pre-READY EOF/signals must cancel startup and clean children within 10s despite 60s bridge constructor allowance.

Validation: cargo fmt/check/clippy/test/release (locked/offline once fetched), bridge-host typecheck, canonical root bun run check, deterministic public M2A tests plus affected M1 regression tests. No live provider calls in this slice. Full M2 still requires full M0 baseline, HTTP adapter and separate live smoke.
