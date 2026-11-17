# Public operation clarifications v1.2

Author: analyst `original_plan_contract`. DR01–DR06, both brief versions and all
78 case IDs/oracles remain unchanged. This accompanies the v1.1 public appendix.

1. VR02 uses `GOOGLE_VERTEX_API_KEY` for both BEFORE and AFTER process bindings.
2. `route.auth.apply(...)` returns Effect `Headers.Headers`, a string-keyed header
   record. Use indexed access or `Object.entries`, not DOM Headers methods.
3. Opaque absence asserts `failure._tag === "AI.Error"`,
   `failure.reason._tag === "InvalidRequest"`, and
   `failure.reason.message.startsWith("Failed to resolve auth config:")`.
   Fixture401 asserts `failure.reason._tag === "Authentication"` and
   `failure.reason.http.status === 401`. Do not rely on the outer Error message.
