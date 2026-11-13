# M0.29.b public unit-check operator v1

Only the MAIN tester may use this operation after reading paired tester amendment v1.0.12. No application/Original CLI/build/Git operation is authorized. Do not read the runner or its private records/logs; use its public stdout only. This does not create OS-level source isolation.

From `/home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e`, execute exactly (flags in this order):

```text
/usr/bin/python3 -B /tmp/readonly-public-unit-operator.py --main-sha256 MAIN_SHA --helper-sha256 HELPER_SHA
```

MAIN_SHA is the SHA256 of the owned C main testfile after edits; calculating that own-file hash is allowed. HELPER_SHA is supplied by Root: currently `4019804c322d1d830386cf26c1cd2380091d7ef17fa7f00817d13bc22818f51b`. Do not read helper implementation to obtain it. No path, command, environment, round-number or manifest override is accepted. Fixed inputs are the existing public operation-v3 artifacts and designated C unit tests; the process sets the correct test cwd. Both sources must remain unchanged during the run.

Output is one JSON object. Public fields: operator_contract/category, evidence_id, test_count, exit_code, elapsed_seconds, guards (exact public SUBJECT:OPTB-GUARD), main/helper SHA and sources_unchanged. Source mismatch reports actual hashes only. Private raw output is never emitted. No traceback, exception message, operands, configuration or source snippets are part of this API.

| Category | Process exit | Action |
| --- | --- | --- |
| PASS | 0 | Stop editing; send final hashes/evidence ID to Root |
| FAIL | 1 | Correct only owned tests under public contract; after two unsuccessful rounds HOLD for analyst |
| SOURCE_MISMATCH | 2 | Check correct owned path/hash; no tests executed |
| INPUT_REJECTED | 2 | Correct only the two required SHA arguments; no tests executed |
| HOLD_RECHECK | 3 | Stop and ask Root for analyst recheck |
| OPERATOR_FAILURE | 4 | Stop; send category/evidence ID to Root; never read raw operator logs |

Raw reports are retained by Root and can be referenced only as opaque evidence IDs. If FAIL lacks a sufficient public diagnostic, ask Root for sanitized public failing-case facts. Never inspect private log paths, runner source, other-agent reports or opaque historical input. This authorization begins at next actual unit round12 and stops after two unsuccessful runs pending analyst recheck. Root alone resets authorization following recheck. Do not call again after PASS; Root independently executes final validation and review.
