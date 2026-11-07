# Public tester brief M2A v1.2

Apply the analyst-approved [v1.2 public addendum](rust-m2a-public-addendum.md) over the v1.1 public contract. Include the clarified observable behaviors in public CLI/HTTP tests. Storage expectations require no new fault-injection framework or destructive database tests.

Requirements M2A-01 through M2A-08 are defined completely in [public contract](rust-m2a-public-contract.md). Return test plan first. Test public CLI/JSONL, provider HTTP and database lifecycle only; do not read/search production source, inspect internals or use private helpers. Own only the test paths in M2A-08. Include transformed echo round trip, boundaries, fragmented SSE, durable admission/idempotency, cancellation/restart and pre-READY shutdown. Use synthetic credentials only. Send concise sanitized public failure results; avoid implementation tracebacks in shared output.
