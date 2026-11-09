# Native Instructions — implementation brief v1.4

Implement NI01–08 under rust-native-instructions-public-contract.md v1.4;
all unchanged v1.3 requirements remain normative. This remains staged opt-in,
not whole Instructions/M3/default acceptance.

NI06 correction: preserve accepted JSON losslessly in CRUD/listing, blobs,
canonical hashes, hash-only state references and frozen/public history. Normalize
only a transient provider-preparation copy to well-formed Unicode: lone code
units become U+FFFD, valid pairs and literal ASCII escape sequences stay intact.
Match recursive string/property-name normalization and ordinary enumeration/key
collision behavior for relevant existing shapes. Do not canonical-sort provider
payloads, decode embedded escape text, or persist normalized values.

Production ownership for this amendment: rust/cli/src/agent/logical.rs provider
preparation and a narrowly necessary helper in rust/cli/src/instruction_json.rs.
General serialization/storage stay lossless. No new public fields, endpoints,
test seams, speculative shapes or unrelated refactor. Draft source inspection
is not native runtime proof. Require context/history/wire evidence.

NI03: retain fresh observation for every provider-attempt preparation, including
retry/recovery, epochA plus chronologicalB, revision continuity and native M3D
counters. Genuine reference restart must be rerun after test-owned cleanup repair.
NI01–05/07–08 remain unchanged: activation/discovery/unavailability, source order,
first blob identity and hash-only maps, exact renderings, errors, remaining parity
and all checks. No other production correction authorized by this amendment.

Tester owns dedicated NI tests/fixtures; coordinator owns frozen artifacts/runs.
Run affected boundary/retry/restart, required broader checks and final review.
