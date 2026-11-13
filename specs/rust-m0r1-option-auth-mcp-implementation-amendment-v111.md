# IMPLEMENTATION BRIEF — M0.29.c v1.1.1 amendment

Scope remains preparation only:21 records,65 original variants,80 planned rows. Runtime outcomes remain capture_required where unobserved. Production preparation-tool ownership is unchanged; Root alone invokes it.

The acceptance checker belongs to the tester, in rust/e2e/tests/cli-option-auth-mcp/test_auth_mcp_options.py. It is not an exported application API. Preparation output must support this documented test-owned interface:

- load_public_bundle(manifest_path: str) -> dict
- validate_inputs(bundle: dict) -> None

validate_inputs performs no file I/O. Invalid input raises ValueError with exact safe text <subject>:<guard>. No raw operands, credentials or private diagnostics.

The package comprises eight JSON files: input-manifest.json, obligations.json, case-plan.json, execution-mask.json, reuse-bindings.json, predicate-contracts.json, fixtures.json, observation-schema.json.

A separately Root-curated original-obligations-source.json provides independent public normative anchors: original declarations/variants, approved reuse eligibility and the literal/reset contracts needed by the preparation checks. Publish and hash-bind those anchors before checker GO. Do not expose internal reports or operator code.

The manifest declares the seven document Refs and the separate normative-source Ref. No directory scanning or implicit dependency discovery. Opaque provenance remains descriptive and is never opened.

For negative tests, copy decoded public documents in memory. Rebind only non-target public Ref metadata and corresponding manifest bytes to isolate the intended guard. Never modify normative anchors, qualified source identities or expected contracts to accommodate corrupted observations.

Stable guards:
- OPTC01.DECLARATION, OPTC01.VARIANT, OPTC01.REUSE_SCOPE
- OPTC02.SELECTION
- OPTC03.ANSWER
- OPTC04.LITERAL, OPTC04.RESET
- OPTC05.INPUT_REF, OPTC05.PRIVACY, OPTC05.SCHEMA
- OPTC06.READINESS

Preserve existing script ownership and all preparation gates. No application execution or behavioral acceptance is added.
