# Private operation supplement v1.1

US01–US06 remain unchanged. Use clean V2 baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and owned roots. Project @opencode/sdk, @opencode/plugin and the pinned hydrated SDK Effect dependency. A projected complete top-level node_modules alone does not supply these direct imports. Use isolated in-memory database, empty owned configuration, no model fetching and no filesystem watchers. Pin collected source and fixture hashes before and after.

Promise runs OpenCode from @opencode/sdk, awaits close in a finally and checks cleanup afterward. Effect runs OpenCode from @opencode/sdk/effect and checks cleanup after Effect.scoped returns. Both use public list and RPC echo at the owned workspace location. Use external deadline and reap receipts. Scope and selected method IDs remain unchanged.
