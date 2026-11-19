# Native RPC errors implementation brief v1.1

RE01–06, M0.40.r03, 1-099. M0.40.r02 accepted. Use the pinned authenticated native server-process profile with the unchanged Promise compatibility fixture and a distinct synthetic failure plugin.

Bind exact unavailable RPC and missing method responses. Use the synthetic plugin for deterministic input/output validation, a declared typed error with data, and a thrown handler error with a redacted private sentinel. Validate exact statuses and bodies from the binding. Malformed envelope [] follows the RE05 schema-error contract below. A valid unchanged echo after the failures retains exact success.

Bind fixture/module/source identities and actual EOF/scope/exit/reap/ECONNREFUSED cleanup. Keep error proofs scoped to selected configured tests. Disconnect/reconnect remain separate tasks. Require independent public checks, review and canonical check.

RE05 revised. Project-wide SchemaErrorMiddleware transforms payload decoding errors into HTTP400 InvalidRequestError. Require exact keys _tag, kind and message, with kind Payload and a nonempty diagnostic. Bind protocol/src/api.ts, protocol/src/errors.ts, server/src/routes.ts and server/src/middleware/schema-error.ts. Attempt2 proved status400 and nonempty bytes plus six exact preceding RPC errors. The body and lifecycle require validation.
