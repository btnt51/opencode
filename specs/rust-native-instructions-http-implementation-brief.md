# NI HTTP qualification — implementation brief v1.0

Requirements NI01/02/06/08, unchanged Native Instructions public contract v1.4
and inherited M2B transport. Qualification only; production write paths NONE.
Observed public failures require classification before implementation assignment.

Fresh tester owns ONLY new rust/e2e/test_native_instructions_http.py and
fixtures/native-instructions-http/**. No imports/edits of existing NI tests or
helpers; preserve frozen inputs/artifacts and other writers.

Qualify real raw HTTP commands/live SSE: lossless scalar/nested strings and JSON
object property names, numeric normalization/rejection, normalized262144-byte value
limit and atomic rejection, correlated envelopes, exact Instructions delta/text/
hashes/revision and matching public history. Entry names retain ASCII restrictions;
JSON property names inside values are separate.

Use executed public baseline matrix ni-json-baseline-r1/json-boundary-observations.json.
Its V2 endpoints/envelopes differ from experimental native transport; compare
semantic outcomes. Entries/hash/frozen SSE text/history preserve accepted UTF16;
provider preparation alone normalizes under NIv1.4. Literal escape text stays literal.

Root supplies immutableNI binary/Bun/host, owned roots, synthetic token and loopback
Chat provider. Old4ff is not NI-capable. Plan first. Root owns application runtime.
Require raw-byte evidence, faithful SSE reader errors/order and full socket/process
cleanup. No parity verdict follows from this brief; required regressions/review remain.
