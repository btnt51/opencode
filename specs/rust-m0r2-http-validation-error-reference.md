# Server info validation and managed readiness

The selected server.info operation is GET /api/info. Its endpoint has no path parameters, operation query fields, body schema or input defaults. It inherits a schema-error declaration for HTTP 400 with InvalidRequestError, a required message and optional kind and field. The declaration supplies no operation-specific malformed-input witness.

| Response context | Status | Readiness Retry-After |
| --- | ---: | --- |
| Ready application | 200 | absent from this branch |
| Managed response sampled while starting | 503 | 1 |
| Managed response sampled while failed | 500 | absent from this branch |
| Managed response sampled while stopping | 503 | 1 |
| Managed response sampled as ready without application dispatch | 200 | absent from this branch |

All five [contract cases](evidence/rust-m0r2-http-validation-error/catalog.json) preserve the identity body with version, pid, urls and paths.tmp. The application handler falls back to unknown if its version is absent; managed readiness uses the supplied version. The managed branch supplies this body even for 500 and 503 responses.

The accepted ready-success observation comes from M0.38.r01. The other source branches are documentary. This qualification observes no new error or readiness transition and assumes authentication is satisfied. Authorization, CORS and Location checks belong to the next story.
