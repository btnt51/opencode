# Native Instructions HTTP subset — qualification

2026-11-09: qualified for the declared NI-HTTP-QUALIFICATION v1.0 subset
(NI01/02/06/08). This does not accept whole Instructions, M3, V2 API parity or
default activation. No production code changes belong to this qualification.

Immutable candidate:
`rust/target/native-instructions/candidates/native-instructions-v14-date-r1/opencode-rust`
SHA256 `c404111c010f2c9209f8ec49e02db2a1e7367e41b6511888c109a1e93fe83fa2`.
Independent HTTP test SHA256:
`6cbf6003a0b4388daeb59a976c8b3c294a6b409015b3df372eb038f4af270e70`.

Final full run `rust/target/qualification/ni-http-final-r9.log` and `.exit.json`:
4/4 tests passed in36.975s; test/binary hashes unchanged. All4 retained per-profile
artifacts in `ni-http-final-r9/` report clean shutdown and no cleanup errors.
Final affected read-only review is CLEAR. Earlier green runs remained unqualified
until review gaps were fixed; all earlier logs/artifacts remain preserved.

Declared coverage: raw UTF16 scalar/nested/property-name CRUD, numeric normalization
and malformed rejection, correlated command errors, off-mode known/unknown Sessions,
exact262144/262145 normalized-byte string/key-growth boundaries including escaped
emoji with raw size different from normalized size, atomic rejection, live SSE
initial/delta/hash/revision/text, lossless chronological history and actual normalized
provider messages. Three successful correlated primary executions prove A baseline,
one B update and unchanged preparation. Raw HTTP/SSE/provider bytes, headers/order
and cleanup/parser evidence are retained losslessly; provider response occurrences
are recorded once. Tests do not constrain semantically equivalent JSON escape spelling.

Test ownership remains rust/e2e/test_native_instructions_http.py. No private source,
SQL helpers or other test-module imports were used. Required broader NI/retained
checks and final whole-NI review remain open. Optimized binary qualification remains
separate from this debug-candidate evidence.
