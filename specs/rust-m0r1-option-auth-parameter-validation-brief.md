# Auth parameter acceptance — public tester brief v1.1

Task: `M0.29.r03.auth-parameters`, current attempt 4/14.
Provide a validation plan first. Validate only explicitly authorized public JSON;
no application execution, source inspection or test writing.

- **AUTHACC01:** Exactly 13 records, 40 original variants and 51 unique mapped
  auth cases. Preserve IDs/text and every mapping. Login16/logout12/switch12
  variants. Login has standalone/server/target/method/answer; logout and switch
  have standalone/server/target/credential.
- **AUTHACC02:** Each mapped case accounts separately for stdout, stderr, exit,
  selected value/default and effects. Check omission, explicit values, empty versus
  missing, true/false/negation, connection conflicts/errors/prefix placement and
  repetitions/cardinality. URL U plus false/negated selects U despite environment
  V; omission selects managed V; standalone selects private. Login adds a
  credential, logout removes selected A, switch activates B while preserving all
  credential fields. Applicable observations preserve unselected profiles,
  sentinel, environment authentication and unrelated files. Omitted/empty methods
  select the sole connect method; env methods are excluded. Form defaults depend
  on the supplied fixture. First `=` splits the answer; last duplicate wins;
  100 admitted versus 101 rejected remain distinct.
- **AUTHACC03:** Parser rejection has help on stdout and diagnostic on stderr;
  handled auth errors use stdout error/Failed. Do not transfer historical exact
  bytes between different commands. Each dimension has applicable evidence or a
  blocking gap. Exact/related/source-derived evidence stay distinct. Nine route
  executions are not fourteen executions. Record passes only when all variants
  pass. Final references/hashes/review links must resolve before promotion.
- **AUTHACC04:** Only eligible auth records promote. Full promotion yields
  890 accepted/79 missing/969. Preserve eight MCP acceptances, frozen inputs,
  prior acts and parent/profile/whole-command statuses. M0 remains 28/65.

Allowed: `specs/rust-m0r1-option-auth-parameter-public-coverage.json`,
`public-inputs.json` and `public-projection-check.json` in the task evidence
directory, and the nine sanitized public route observations explicitly listed in
coverage `allowed_public_evidence`. Source/qualification/archive/operator paths
are opaque metadata, not permission to open them. Safe marker values and public
API responses are allowed. Do not follow a source-bearing reference.

Safe operations: JSON/hash/reference checks on allowed files, coverage and count
comparison, observable contract and public readback comparisons. Proposed
integration preservation hashes are coordinator attestations; reviewer verifies
the private full diff. Report actual checks, limitations and blocking gaps.
