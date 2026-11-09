# Implementation brief v1.4 — M0-R1 CLI coverage checkpoint

Task M0-R1-CLI. Normative companion rust-m0r1-cli-public-contract.md.
R1C01: Account for 45 canonical nodes, 121 local parameters, declared global
print-logs and sole command alias update.
R1C02: Complete46-path help corpus: reuse7 accepted help observations; capture39
remaining canonical paths in companion order.
R1C03: Capture23 additional fixed source-confirmed invalid cases, including
--days=-1 nonnegative schema rejection.
R1C04: Preserve verified identity, official startup v1.6, twelve-control gate,
fresh state per case, bounds, supervision and cleanup.
R1C05: Independent source/public expectations; raw captures remain unproven.
R1C06: Bind evidence and account remaining obligations without handler/fullCLI/
Rust/M0 qualification claims.

Own new rust/tools/probe-cli-coverage.ts; shared production edits ONLY under
rust/tools/cli-runtime/**. Reuse existing containment. Original controller public
behavior unchanged. No application/accepted artifact/historical fixture/capture/
generated-client edits. You are not alone; preserve others. No arbitrary caller
argv, external case file or payload override. Verify accepted declaration artifact
SHA6f1e5b20ed261b5af5585c876cd4711507300ff04d7700726c47b98530464415.

Public CLI Bun --no-env-file ABS/probe-cli-coverage.ts --preflight|--run. Original
argument/config/error semantics and OPENCODE_M0L_BASELINE_ROOT preserved; usage names
new script. Same ordered transport/schema/identity/isolation/cleanup/capture fields,
schema_version1, task M0-R1-CLI, exact62 cases (39help then23invalid). Limits15s and
1MiB/stream. All raw qualifications unproven. Limitations exact companion six.

Source findings: FLAGS omitted without visible locals; ARGUMENTS/SUBCOMMANDS only
when applicable; booleans omit type labels. Positional variadic minimum determines
requiredness. API missing request is argument cardinality error. Local spelling,
type and aliases match own FLAGS row; API -H is case-sensitive, unlike global -h.

Tester owns new rust/e2e/test_m0r1_cli_coverage.py and fixtures/m0r1-cli-*.
Coordinator owns briefs/companion, specs/rust-m0r1-cli-qualification.json and status.
Freeze full expectation fixture before NEW capture. Root owns all runtime; author
static/syntax/type/lint only. Review changes and successful preflight before capture.

If shared production changes: actual ORIGINAL controller --run must still select
exact28 cases; adjudicate fresh original report against accepted expectations.
Historical replay alone is insufficient. Also run original controller8 tests and
original adjudication11 tests; preserve historical6b7f...3faf observation. Required:
affected strict/lint/AST, canonical bun run check, new independent tests, accepted
input guards and final review. Record source/declaration/fixture/test/controller/
report hashes, ordered judgments,46-path/121-param accounting and remaining gaps.

Root report envs: OPENCODE_M0R1_CLI_REPORT run, _PREFLIGHT_REPORT preflight,
_ACCEPTED_REPORT immutable old capture. Positive preflight only explicit
OPENCODE_M0R1_CLI_ALLOW_PREFLIGHT=1. Missing qualification inputs fail/no skips;
negative-argument checks may run independently. Preserve positive/schema/config/
environment/default/handler/global-action/platform/Rust obligations as open.


## Public classification clarification v1.2

R1C01–06,62 cases, transport/hashes/operations/scope unchanged. Replacement matrix
supersedes ambiguous bare-name notation: --prefix ALWAYS flag, angle brackets
ALWAYS positional. SERVER=--standalone:B,--server:S; PERMISSION=--auto:B,
--yolo:B(hidden),--dangerously-skip-permissions:B(hidden). Root/mini --prompt is
flag; --url/--method/--directory/--session flags wherever prefixed in matrix.

45canonical nodes;121localparams=93flags+28positionals. Flags:44boolean,36string,
6integer,4choice,3key=value. Positionals27string+1choice.16short-alias occurrences,
5hidden localflag occurrences. Print-logs global outsidecounts. API argument name
contains spaces and | and is ONE requiredvariadic argument.

USAGE ALWAYS includes [flags], evenwithoutlocalFLAGSsection becauseglobals exist.
Optional positional [<name>], optionalvar [<name...>], required <name>/ <name...>.
Root has directchildren; canonical paths formtreefromfullmatrix. Preserve all prior
row/section/token/diagnostic/mutation/transport requirements. Corrected expectations
must freeze before capture. No production behavior change/new case authorized.


## Correction acceptance v1.3

The v1.3 appendix in rust-m0r1-cli-public-contract.md is normative and supersedes
conflicting v1.2 matching rules. Production, R1C01–06 and 45/121/62 scope are
unchanged. Validate the full original28 report and select seven help IDs; accept
realistic row/description layouts and related diagnostics; preserve inherited
status-dependent transport gates. Add independent positive/negative fixtures.
Root first validates compatibility with the accepted seven public help documents,
then runs mutations and affected review before any new62 capture. Freeze first;
no capture-derived oracle or handler/fullCLI/Rust/M0 qualification.

Debug paths help must advertise all ten distinct choices db/home/data/config/cache/
state/tmp/bin/log/repos in descriptive text, allowing wrapping and whole tokens.
The declaration remains name choice with optional indication; no enumerated type
suffix is required. Its invalid-name diagnostic separately includes all ten.

## Public null-version clarification v1.3

From tracked workspace manifests at pinned commit
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, ONLY these packages omit their own
version property. B denotes the report's absolute verified baseline root:

| Package | Expected package root |
| --- | --- |
| @opencode/console-resource | B/packages/console/resource |
| @opencode/posts | B/packages/posts |
| @opencode/script | B/packages/script |
| @opencode/storybook | B/packages/storybook |
| @opencode/files | B/services/files |
| @opencode/www | B/services/www |

A null-version dependency must use one exact name above. Normalize absolute POSIX
paths and compare complete components: both resolved and realpath remain within
normalized B; realpath additionally lies within its mapped package root.
B/../outside escapes; B/packages/script-other is not B/packages/script.
Resolved may use a workspace symlink alias under B/node_modules if normalized
containment holds and reported realpath reaches the mapped package root. Merely
residing under B/node_modules permits no null version. Root's identity verifier
proves manifest bytes/actual symlink resolution; tests validate reports against
this frozen mapping without reading the filesystem behind reported paths.
Counts/cases/scope unchanged.

## Public diagnostic clarification v1.4

R1C01–06, 45 canonical commands, 121 parameters, 62 cases, ownership and every
other v1.3 guard remain unchanged. Only the following three wording criteria
supersede conflicting earlier text. These are source-verified refinements of
existing semantic requirements. Preserve pre-capture oracle SHA256
96fb7f2be5aa2f39bd520a5ed91db227c3dfe2a8fbf58ea06ee1c0e05c3bdcf5 and unchanged
capture SHA256 2552a0381feec2aab79a805228d0a2be616f2b7d1b8f2cd985c0fef39a298523.
Record the corrected oracle separately. Reuse that observation; no recapture is
necessary or authorized for these expectation corrections.

1. auth-list-invalid-format requires invalid-value class, --format, exact quoted
   m0r1-invalid, and distinct expected alternatives default/json in the SAME
   statement. Literal choice is unnecessary:

```text
ERROR
  Invalid value for flag --format: "m0r1-invalid". Expected: "default" | "json"
```

2. serve-empty-cors requires empty-value class, --cors and the nonempty-string
   schema constraint. Supported schema wording expresses length at least1;
   neither nonempty nor string must literally appear:

```text
ERROR
  Missing value for flag --cors. Expected: Schema validation failed: Expected a value with a length of at least 1
```

Generic Expected:string, minimum length0, or a constraint in another diagnostic
fails. Earlier supported nonempty spelling variants remain semantic equivalents.

3. root-invalid-auto requires invalid-value class, --auto, exact quoted
   m0r1-invalid and all TEN expected boolean lexemes as distinct alternatives
   associated with its expected-value clause. Literal boolean is unnecessary:

```text
ERROR
  Invalid value for flag --auto: "m0r1-invalid". Expected "true" | "yes" | "on" | "1" | "y" | "false" | "no" | "off" | "0" | "n"
```

Allow existing wrapping and ERROR/ERRORS headings. Keep statement relationships;
whole-document tokens cannot satisfy these rules. Add realistic positives without
the formerly required generic words and isolated negatives for removed alternatives,
changed constraints, mismatched subjects/values and split unrelated statements.
Tester edits only authorized test paths and reads no production/observations.
Root reruns independent adjudication and affected checks, followed by review.
No production/capture changes, new cases or handler/fullCLI/Rust/M0 acceptance.
