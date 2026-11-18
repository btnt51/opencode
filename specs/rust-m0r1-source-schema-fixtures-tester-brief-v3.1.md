# M0.49.r01 runtime-binding supplement v3.1

SF01–SF06, the public v3.0 manifest, structural inputs, 117 closed databases and master hashes remain valid. The hash-bound runtime supplement replaces the old readiness path and clarifies runtime operations.

- Authenticated GET /api/info is readiness. Accept HTTP 200 only with a flat object containing version, positive PID, owned URL membership and paths.tmp. HTTP 503 with that typed object is retryable; HTTP 500 and other or malformed responses fail. Use the remaining startup deadline for each request. The readiness PID is the cleanup PID.
- Managed service status stdout is the owned URL plus LF. It does not contain a PID.
- The authenticated migration endpoint uses HTTP 200 and a flat status. Required and running retry, completed is ready and error fails. Running progress has a string label and optional nonnegative integer numerator and denominator. Error has a string error. Poll within the migration deadline.
- Use GET /api/session/{id} for the absent case, then exact CLI failure and unchanged session membership.
- Compare expected info fields individually and projected ordered messages. Compare complete CLI and HTTP transfers after independent oracle checks.
- All argv strings include the decimal port. Run exact standalone preflight and version check before service configuration.
- Persist command intent, exit and partial output on timeout. Verify cleanup for the owned service and record an unobserved PID accurately if startup fails before readiness.

Use only previously supplied public inputs and the v3.1 runtime supplement after checking its SHA. The selected first run covers the earliest ordinary success case. Next and expected rejection require their declared operations before those states run. Do not read private sources or rebuild the verified masters.
