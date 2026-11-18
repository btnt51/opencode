# M0.35.r02 implementation brief v1.0

LA01 binds exactly 127 Legacy operations at source pin e51fc3232e41bfaa73e7d324f0d40112337b04a0 and classifies all 61 V2 IDs separately. Use stable leaf IDs with the legacy-api prefix and the exact operationId. Classify by typed declarations and operation IDs, including the three V2 project-copy operations outside /api.

LA02 preserves exact request parameters and request body definitions. The generated SDK omits legacy body requiredness. Keep this metadata separate from server payload validation.

LA03 and LA04 preserve every declared success status, media type, schema and error response. Publish the transitive closure of 294 referenced schemas without expanding recursive references. Bind each leaf to its pinned OpenAPI JSON Pointer and to a typed route identifier in the source proof.

LA05 records the two SSE transports, raw diff media and PTY WebSocket upgrade. Keep conditional server auth, CORS and raw-handler responses in the source overlay. The projection retains only generated SDK error declarations.

LA06 accounts for the raw docs and UI hosting routes and proxy middleware. The deliverable is documentary source evidence. New Original runs and runtime observations are zero.

The coordinator owns the reference and evidence in specs. There are no application or test writes. Independent public QA receives the approved contract oracle, catalog and reference prose. Opaque authorities are hashed as bytes. Require source equivalence, independent QA, canonical and format checks, and final review.
