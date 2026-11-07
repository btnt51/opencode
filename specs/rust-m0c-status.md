# M0C HTTP declaration reconciliation

2026-11-08. Contract: [implementation v1.1](rust-m0c-implementation-brief.md), [public tests v1.1](rust-m0c-tester-brief.md).

The deterministic report `rust/baseline.http.json` reads only two Git blobs at baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. It reconciles 136 OpenAPI operations on 113 paths with 140 audit table rows: 136 routes and four removed placeholders. The audit header's 139 is historical. Of the route tuples, 134 match exactly; OpenAPI-only entries are POST fs/write and location/reload, while audit-only entries are GET/PATCH config/preferences. Historical audit decisions remain unchanged.

Validation: strict new-tool typecheck, existing inventory and behavior generator checks, workflow YAML parse, and canonical root Bun check (35/35 cached) passed. No provider calls or runtime API changes. Independent public suite passed five tests; coordinator repeated with explicit OPENCODE_BUN: five passed in 1.046s. Final affected review passed after correcting test runtime selection for CI and strengthening schema/limitations assertions. Workspace-independence fixture was optional and not exercised; immutable Git input usage received static review. Remote CI was not run.

This establishes declaration differences only. Assembled server/custom transports, real consumers, live behavior, full M0 and Rust V2 parity remain open.
