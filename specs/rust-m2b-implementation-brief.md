# Implementation brief M2B v1.1

Apply [v1.1 public addendum](rust-m2b-public-addendum.md). Preserve full raw-body limit and retry precedence; no smaller limit due to private serialization. A small solution: numeric child IDs0..9, at most ten dispatched child commands, bounded waiting within sixteen unresolved HTTP submissions. Project recognized fields; normalize invalid replacement field types only if all observable outcomes remain identical, without rejecting before durable retry checks. No extra lookup/retry protocol or enlarged core frame limit needed.

Implement M2B-01..08 in the normative [public appendix](rust-m2b-public-contract.md). M2A public v1.1/v1.2 remains authoritative for existing agent behavior. This slice is experimental, not V2 compatibility or full M2 acceptance.

Production ownership: rust/cli/**, rust/Cargo.toml, rust/Cargo.lock only. No tests/docs/workflows/generated clients or other packages; coordinator owns docs/CI. Preserve others' edits.

One native HTTP server owns one same-binary agent child running accepted Rust loop. No TS SessionRunner, duplicated session state or Bun provider orchestration. Prefer transport supervisor over broad agent refactor. Unique private child correlation IDs restore original public IDs even concurrently repeated. Replies route independently from events. Dispatch admission response before broadcasting execution.started; receipt ordering across sockets unspecified.

Implement launch/token/loopback/readiness M2B-01, authenticated status/media/body routing M2B-02, existing durable commands M2B-03, ordered bounded live SSE M2B-04, disconnect and explicit interruption M2B-05, owned cleanup M2B-06 and all stated resource bounds M2B-07. Drain child stdout regardless of subscribers; never block command processing on subscriber writes. No handwritten general HTTP parser.

Use cached Hyper/Tokio dependencies where suitable, exact direct pins, Rust1.85.1 and locked reproducibility. Existing Linux child helper installs signal handlers and PDEATHSIG; spawn from stable main/currentthread and avoid competing handlers. Reap owned agent and preserve Bun descendant cleanup on every exit. Stdin ignored in serve mode. Never read .env or expose auth/provider tokens.

Required checks: fmt/check/clippy/test/release locked/offline, bridge-host typecheck, root bun check, new public M2B and retained129 bridge/bootstrap+33 M2A. Coordinator can execute runtime/regressions; report actual own checks. No live calls in this deliverable.
