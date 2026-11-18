# M0.35.r02 public record clarification v1.1

Join Legacy and V2 by operationId. A Legacy leaf also has a namespaced id. Each excludedV2 record contains operationId, method and path.

The public oracle operations object is keyed by operationId. Each value includes method, path, pointer and declarationSha256. Compare the catalog leaf origin.pointer to the oracle pointer. Schema digests are in schemaSha256, keyed by plain component name. Both documents expose excludedV2. The PTY leaf serverOverlay has success, rawErrors and authorityRefs. Each raw error has numeric status, body and condition. LA01–06 remain unchanged.
