# Pair URL validation — public tester brief v1

Task M0.29.r04.pair-parameters, attempt4/14; attempts1–3 metadata failures retained; requirements PAIRP01–03.
Provide plan first. Use only designated sanitized public files.

- **PAIRP01:** Exactly1record/3variants/4inputs: omitted, literal valid HTTPS override, explicit empty URL, missing flag value. Preserve IDs and argv.
- **PAIRP02:** Each input needs stdout/stderr/exit/value/effects. Empty is URL-validation rejection; missing is parser rejection. Neither falls back to default or starts handler service work. Default uses managed-service URLs/qualified loopback advice. Valid override is normalized and advertised without contacting that destination; link uses origin/connect, while managed-service/password preparation still occurs. Exact and related override/parser observations stay distinct. Preserve natural occupied-port failure and its timing scope.
- **PAIRP03:** Validate only hashes/descriptors/decoded-match attestations. Do not inspect passwords, credential fragments, full stdout or QR cells. QR is presentation proof only; no decoder correctness or universal dimensions across changed URL lengths. Preservation/cleanup claims stay within supplied evidence scope.

All5dimensions supported and final hashes/review required for exact-one projection
950/19/969. Remaining16parameters54variants+2profiles;M028/65partial.
No wholeCLI/profile/Rust/fullM0 acceptance. No new runtime is prescribed.
Opaque paths/hashrefs/PIDs/timestamps and safe publicAPI state are allowed identity
metadata; do not follow private paths. No source snippets/tracebacks/encoded code,
application execution, source inspection, test writing or edits. No strict OS
source isolation claimed. Authorized evidence list follows later.
