# M2B status

2026-11-07: **M2B experimental HTTP adapter accepted**. Normative [public contract v1.0](rust-m2b-public-contract.md), [v1.1 clarification](rust-m2b-public-addendum.md), [implementation brief](rust-m2b-implementation-brief.md) and [independent tester brief](rust-m2b-tester-brief.md) are settled.

Deliverable: authenticated loopback HTTP command and live SSE transport to the accepted Rust M2A agent. Existing JSONL behavior and JS plugin bridge remain regression requirements. Initial HTTP run: 20 cases in 287.395s, two test-fixture failures corrected. Review identified and closed malformed MIME acceptance and strengthened SSE/timeout/startup coverage. Static review now passes. Affected pre-ready SIGINT/SIGTERM case passed in 21.073s. Final HTTP run passed all 23 cases in 298.257s. All 162 retained cases passed in 1523.794s (129 bridge/bootstrap and 33 M2A JSONL). M2B is accepted as this experimental slice; full M2 remains open.

The `/experimental/m2` namespace does not claim existing V2 client compatibility. Full V2 HTTP/SSE/placement semantics, full M0 baseline and separate live smoke remain later gates; this slice does not accept full M2.

Evidence: `logs/m2b-e2e-final.log`, `logs/m2b-retained.log`, `logs/m2b-report.json`. The repeated startup-signal case is a subset of the 23, not another distinct case. Release SHA256: `7ad3453cc46ff5d5bc42e6e93c74f861526bcda5e8afc32c94d58dcde4c9f694`.

Final checks passed: Cargo fmt/check/all-target Clippy with warnings denied/test/release, host typecheck, root Bun check35/35 and workflow YAML parsing. Cargo has zero built-in unit tests; observable behavior is checked by e2e. Remote CI is configured but unrun. Queue bounds were reviewed statically, without exact OS buffer saturation qualification. The retained M2A suite emits an existing nonfatal subprocess ResourceWarning. No external model calls or user database operations were made.

The retained run began on the initial M2B build; later replacements changed HTTP-only correlation/MIME parsing in serve.rs. The retained bridge and agent execution paths were unchanged. HTTP qualification used the final release hash above.
