# M0.38.r02 implementation brief v1.0

HV01 binds the same server.info GET /api/info operation as M0.38.r01 accepted attempt 4.

HV02 records no operation-specific request input schema, defaults or malformed-field witness. HV03 preserves the inherited HTTP 400 schema-error declaration separately.

HV04 records the ordinary application response and the four managed readiness conditions. Each readiness branch supplies the same identity shape. Starting and stopping supply retry-after 1. Ready supplies 200 and failed supplies 500.

HV05 reuses the accepted ready-success wire evidence as context. HV06 keeps the five new contract rows source-derived. Managed lifecycle transitions, authentication failures, CORS and Location remain outside the selected contract.

The coordinator owns the evidence under specs. No application or test writes or Original execution are needed. Require exact source bindings, public QA, canonical and format checks and final review.
