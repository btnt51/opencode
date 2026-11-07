# RUST-M2C public operational addendum v1.2

M2C-06/07 clarification; runtime behavior remains unchanged.

Tester may supply a test-owned executable wrapper through public OPENCODE_RUST_BIN. It records its own PID in a test-owned file, then execs the actual compiled CLI. A loopback fixture may signal that recorded PID after observing a provider request. Source belongs under allowed fixtures/m2c paths; resources remain test-owned and must be cleaned up. No private-child discovery, production inspection or new production flags are permitted.

This enables public loss-of-process/final-accounting coverage: null accounting, unsuccessful qualification and no later checks. It need not induce cleanup-unconfirmed. Exercise ordinary deadline cleanup through a held provider response. If cleanup-unconfirmed cannot be safely induced through public interfaces, review its reporting statically and explicitly record the coverage limitation; mandatory runtime requirements are unchanged.

sdk_used:false means no TypeScript AI SDK inference, not absence of SDK use in the fixed JS tool compatibility host.
