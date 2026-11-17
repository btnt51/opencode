# Implementation supplement v1a — existing G01/G08 precision

Prefix normalization removes only lowercase leading http:// or https://, then one
trailing slash; case-sensitive, not general URL validation. G08 strips all trailing
slashes before truthiness: include apiEndpoint only if normalized value is nonempty.
"/" becomes empty and is omitted; enterprise metadata is independent. No change to
nine K facts, requirement IDs, scope, production code or zero-new-Original decision.
