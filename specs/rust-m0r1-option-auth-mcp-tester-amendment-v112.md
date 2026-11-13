# PUBLIC TESTER BRIEF — M0.29.c v1.1.2 — typed preparation bindings

Preparation may be ready while generated credential IDs and future CLI outcomes remain unknown.

A typed binding declares unique symbol/value type; producer and public readback operation IDs; exact integration, connection type, method and declared label; selection of the sole new ID versus the preceding snapshot; nonempty/distinct/stable constraints; every argv consumer and permitted argument position.

Verify operation dependencies and symbol usage during preparation. Do not require literal A_ID/B_ID before public seeding. Later observations must provide actual readback, resolved value and resolved argv. Reject missing, ambiguous, cross-profile or stale bindings.

Public auth setup uses POST /api/integration/ID/connect/key, GET /api/integration/ID, POST /api/credential/ID/activate. Mutations return204; integration reads return {location,data}. Every request uses declared Basic credential and encoded location[directory]. Key methods require type:key; no key-method ID is mandatory.

Expected identities/labels are fixed independently; only newly generated credential IDs are bound from observations. A/B/sentinel IDs differ and remain stable within their dataset. Reset recipes prevent another row's mutation from becoming an undeclared baseline.

For MCP OAuth, the public recipe specifies owned endpoint routes, static client ID, PKCE/callback validation, disabled remote configuration, integration-ID lookup and sole-new-credential binding. Tokens stay synthetic; no external authorization or private credential-store access.

Any declared path/port transformation has fixed rules and resulting hashes. Unlisted transformations fail; historical reuse retains its original qualified scope. The v1.1.1 public-only read allowlist remains in force; opaque sources are never opened.

Every planned row references concrete preparation predicates appropriate to its purpose: answer consumption, selected account transition, configuration destination, parser admission or preservation. Future output may remain capture_required; missing fixture, binding selector, reset recipe or predicate definition may not.

Scope21records/65variants/80rows unchanged. No new scenarios or runtime behavior acceptance.
