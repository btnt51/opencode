# PUBLIC TESTER BRIEF — M0.29.c v1.1.1 amendment

Author the checker itself in rust/e2e/tests/cli-option-auth-mcp/test_auth_mcp_options.py.

Required test-owned interfaces:

load_public_bundle(manifest_path: str) -> dict
validate_inputs(bundle: dict) -> None

Root supplies ROOT_OPTION_AUTH_MCP_INPUT_MANIFEST_PATH. Missing input fails safely. Root runs unittest discovery from rust/e2e; tester does not invoke the preparation tool or applications.

The loader reads exactly these eight package files: input-manifest.json, obligations.json, case-plan.json, execution-mask.json, reuse-bindings.json, predicate-contracts.json, fixtures.json, observation-schema.json.

It may additionally read only the manifest-designated, independently frozen original-obligations-source.json. Root must supply its trusted descriptor before GO. Verify declared readable Ref bytes/hashes. Never open opaque provenance or discover files by scanning.

The decoded bundle exposes manifest, obligations, plan, mask, reuse, predicates, fixtures, observation_schema, normative_source, plus retained public document bytes needed for Ref checks.

validate_inputs performs no I/O and raises ValueError("<subject>:<guard>") on rejection. Subjects preserve exact IDs, including colons; interpret the guard after the final colon. Allowed guards:

OPTC01.DECLARATION, OPTC01.VARIANT, OPTC01.REUSE_SCOPE, OPTC02.SELECTION, OPTC03.ANSWER, OPTC04.LITERAL, OPTC04.RESET, OPTC05.INPUT_REF, OPTC05.PRIVACY, OPTC05.SCHEMA, OPTC06.READINESS.

Required negative outcomes:

- Lost/changed original variant: OPTC01.VARIANT.
- Ineligible qualified reuse purpose: OPTC01.REUSE_SCOPE.
- Changed literal case input: OPTC04.LITERAL.
- Changed reset recipe: OPTC04.RESET.
- Broken readable Ref: OPTC05.INPUT_REF.
- Undeclared readable/private-source access: OPTC05.PRIVACY.

Use the same validator for positive and negatives. Preserve independent normative anchors. Repair non-target public metadata mirrors so unrelated stale hashes do not mask the intended semantic failure.

Negatives may use in-memory copies; temporary public-only package copies under TemporaryDirectory are allowed solely for loader tests. They contain no opaque source contents. Do not execute supplied fixture commands.

Checker GO requires the nine permitted files, trusted descriptors, explicit schemas and independent literal/reset/reuse anchors to be complete. Otherwise report the missing public input; do not invent runtime outcomes.
