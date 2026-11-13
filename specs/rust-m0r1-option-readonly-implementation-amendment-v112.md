# M0.29.b implementation amendment v1.0.12

Root-problem recheck after r10/r11: reference types were confused, not demonstrated private-file access. Audit ALL Ref consumers against their declared kind; no Source/runtime/fixture rewrites. Scope105/96/9/23/76 unchanged.

| Ref family | Validation | Reading |
| --- | --- | --- |
| Public-readable artifact | Allowed identity/path/length/SHA and actual bytes | Only enumerated public inputs |
| Opaque provenance/input | Path/length/SHA tuple, declared opacity, exact cross-binding and logical case/pointer association | NEVER open |
| Historical qualification/archive | Owner-specific original schema/descriptors/permitted proof | No invented flags or new access |

Request source_cli_ref, auth source_environment_ref, original runtime slices and private raw reports are opaque provenance; absence from public_allowed is expected. Compare request source descriptor TUPLE with public literal slice.source_slice and owner.frozen_slice, plus bound derivation/case/pointer mapping. Metadata flags may be at their declared location; extra root_verified or opacity metadata do not change descriptor identity, and fabricated duplicate flags are forbidden. Public literal-case projection is readable; its referenced Original input stays opaque. Do not reduce these checks to descriptor truthiness, change fixtures, or open private sources.

## Main tester unit-execution exception

After publication of the exact [public unit operator contract](rust-m0r1-option-readonly-unit-operation-v1.md), MAIN tester may invoke that fixed sanitized CLI. This narrowly supersedes AST-only execution for that operation; Original CLI/apps/builds/Git, private wrappers and arbitrary commands remain Root-only. Helper author remains AST-only. Source ownership unchanged. Tester must not inspect runner code/private logs/opaqueRefs/other-source implementation or list agent reports.

The runner fixes test paths and manifest, verifies supplied main/helper hashes, runs only designated artifact unit checks, retains raw output privately and emits approved JSON metadata. Unexpected errors expose only a fixed category. After two unsuccessful rounds HOLD for analyst recheck. Root independently verifies final tests/review. This is a workflow permission, not OS confidentiality. Until the published contract is read, Root-only execution remains in force.
