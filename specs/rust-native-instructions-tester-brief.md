# Native Instructions — public tester brief v1.4

Independently qualify NI01–08 against rust-native-instructions-public-contract.md
v1.4. Plan first. Own only rust/e2e/test_native_instructions.py and
fixtures/native-instructions/**. No production inspection, SQL/private injection.
Coordinator executes runtime; syntax/AST only during authoring.

NI06 assert each boundary separately: entries/CRUD, hashes, frozen updates and
public history preserve accepted lone surrogates; passive context/compaction
retains rendered text. Matching http.request and real provider wire are well-formed:
actual lone code units become U+FFFD; valid pairs stay unchanged. model.request
provides identity/routing only. Include actual lone string, literal ASCII `\ud800`,
valid pair, object value rendered as pretty JSON with literal escape text. Do not
normalize evidence or replace escapes inside rendered text. Keep raw wire and
correlate actual Session/kind/request; reference Responses and native Chat may
place equivalent content differently. Do not invent shapes for key collisions.

Retain NI01 activation/off/default/config/recovery validation; NI02 CRUD/isolation,
size and first-stored blob order, same-observation last-source representation,
key-ordered list/authoritative payload enumeration. NI04 exact discovery/source
order/render/hash rules; NI05 genuine unprivileged unavailable project source and
initial blocking/recovery, later retention, correct public error mappings.
Retain raw HTTP versus SDK JSON distinction, finite-number validation, size
limits, canonical hashes and separate representation-order baseline/native probes.

NI03 rerun genuine reference retry/restart under corrected wire oracle. Preserve
epochA/updateB, no duplicate committed updates, original input identity and native
M3D counters. Include wide/lone data through retry/restart. Fix owned reference
control cleanup via actual public SDK/worker lifecycle; no nonexistent methods.
Report original failure and cleanup independently. No restart pass inferred.

NI07 dependencies and NI08 all broader retained/Rust/Bun/review gates stay pending
until separately qualified. Report actual reference/native evidence; source
inspection or static checks do not establish functional parity/default activation.
