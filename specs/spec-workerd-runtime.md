# Workerd invocation reference

M0.56.r03 covers the Workerd entrypoints at OpenCode commit `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. The public factories use injected SQLite Durable Object storage. Keep the host or handler for the lifetime of its Durable Object.

| Public entrypoint | Invocation | Lifetime |
| --- | --- | --- |
| `@opencode/sdk/workerd` | `OpenCodeWorkerd.create` | The Promise host exposes `close()` and async disposal. |
| `@opencode/sdk/workerd/effect` | `OpenCodeWorkerd.create` | The calling Effect scope owns the host. |
| `@opencode/sdk/workerd/effect` | `OpenCodeWorkerd.layer` | The layer scope owns the SDK service. |
| `@opencode/server/workerd` | `ServerWorkerd.create` | The calling scope owns the fetch handler. |

Each SDK case sets a fixed `app.version` and disables model fetching. The expected `server.info()` result includes the same version on both requests. The server case configures a synthetic password. Its expected `GET /api/info` results are 401 without credentials and 200 with valid Basic credentials. Repeat the authorized request through the same handler and observe cleanup on disposal.

The SDK accepts typed object configuration. The server factory accepts configuration content. The Workerd profile uses bundled plugins and injected storage. Local filesystem and process features have no public error mapping in the current witness contract.

The first provisioning attempt used the cached Workerd 1.20260708.1 binary for Linux ARM64, which matches the Wrangler 4.110.0 dependency. TCMalloc aborted during startup on the active 39-bit virtual address kernel. The failure record contains the host details and exit status. [Native provisioning failure](evidence/rust-m0r1-workerd-runtime/failure1.json)

The same unmodified binary ran in an offline ARM64 guest. Wrangler 4.110.0 prepared the pinned consumer with `deploy --dry-run --minify`. Workerd used a fresh writable guest directory for SQLite Durable Object storage. In the earlier in-memory profile, the SQL API was present and rejected all SQL operations. [Storage diagnostic](evidence/rust-m0r1-workerd-runtime/diagnostic6.json)

All four factories passed in the guest. Each case read its configured version twice and performed a SQLite readback. The Server case returned `401`, `200`, `200` in order. The host or scope closed in each case, Workerd exited with code 0, the listener refused a new connection, and the VM powered down. This evidence covers local Workerd invocation in the guest. Managed deployment and native platform qualification remain separate. [Runtime result](evidence/rust-m0r1-workerd-runtime/candidate-attempt8.json)
