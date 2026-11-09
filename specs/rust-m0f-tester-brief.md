# M0F Instructions corpus — public tester brief v1.1

Independently qualify instructions-corpus using [public contract v1.1](rust-m0f-public-contract.md),
M0F01–08. Plan first. No production-source inspection, private helpers, SQL,
application replacement or source-introspection techniques.

Own NEW `rust/e2e/test_m0f_instructions.py` and `rust/e2e/fixtures/m0f/**` only.
Do not change existing tests/fixtures/dependencies or frozen inputs. Shared
workspace access does not imply strict source isolation.

Public test interface is the CLI. Test describe, selected cases and full7-case
execution using coordinator-supplied baseline/Bun paths. Verify flags/errors/exits,
deterministic30-clause catalogue, report schema, raw operation ordering/references,
source identity/provenance, mappings, scope and aggregation. Describe launches no
runtime and writes nothing. Stdout is compact JSON plus LF, byte-identical to
requested output; preflight/publication failure leaves stdout empty and prior
output intact. Semantic failure retains honest JSON evidence.

Full failure-free execution retains required M0F03.runner-gap and exits3; selected
complete cases may exit0. Library unavailability evidence never qualifies durable
unavailable-source runner integration. Verify lane boundaries: library, sdk-http,
native-provider; hook-supplied summary is not native compaction. Do not invent
native target operations or accept unsupported native behavior as passing.

Check real entry size/key/error/durability behavior; baseline vs chronological
updates/removals/no duplicate delta; reopen; successful/failed native compaction
epochs and checkpoint reuse; newest-parent-state older-cutoff fork; move chronology;
stage/clear vs committed revert reset. Passive context hooks differ from routing
model.request and actual wire; no fabricated full wire history. Apply the exact
public framing and profile expectations from the contract.

Negative cases cover invalid arguments/unusable paths, dirty/additional/escaped
runtime inputs, publication failure/preserved output, and honest operation/cleanup
failure. Coordinator supplies opaque negative roots/failure fixtures as necessary;
never inspect their production implementation, emulate success or modify application
databases. Require genuine raw observations for passed clauses and actual closure
of owned processes/resources/state on failure as well as success.

Use Python stdlib and public runtime tools; no external providers, credentials or
.env. Root supplies paths/provenance operations and owns runtime. From rust/:
`PYTHONPATH=e2e python3 -m unittest -v test_m0f_instructions`. Syntax/AST checks only
during authoring. Return plan before edits, then test hashes/selectors/syntax and
sanitized public failures. Do not read implementer reports/diffs or other production
sources. Requirements change only through revised paired briefs.
