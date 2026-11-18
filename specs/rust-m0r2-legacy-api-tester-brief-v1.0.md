# M0.35.r02 public tester brief v1.0

LA01 verifies 127 Legacy operations over 109 paths and 61 V2 operations. All 188 exact operation IDs are unique. A Legacy leaf ID has the legacy-api prefix followed by the exact operationId. The three V2 project-copy operations outside /api remain V2.

LA02–04 compare each Legacy method/path and JSON Pointer against the public oracle. Recombine successResponses and declaredErrorResponses into responses with the exact request keys. Hash this JSON using the oracle serialization. Verify all 294 schema hashes and traverse the local references to prove closure. JSON Pointers use ~1 for slash and ~0 for tilde. Preserve absent requiredness in the 44 SDK request body declarations.

LA05 verifies the SSE event schemas, raw diff media and the distinct PTY SDK declaration and WebSocket overlay. Conditional browser and auth constraints do not establish an observed browser result.

LA06 verifies raw hosting dispositions, no new runtime tests and no parent or epic acceptance. Read only manifest decode entries. Verify byte sums for hash-only paths without decoding them. Compare structured fields deterministically and read limits prose manually. Return a plan before checks. No writes or application execution are needed.
