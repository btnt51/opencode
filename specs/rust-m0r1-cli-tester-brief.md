# Public tester brief v1.3 — M0-R1 CLI coverage checkpoint

Task M0-R1-CLI, R1C01–06. Plan first. Read ONLY this brief, normative
rust-m0r1-cli-public-contract.md, referenced M0L public transport contract and owned
tests/fixtures. No production/source/history investigation or capture-derived oracle.

Own ONLY new rust/e2e/test_m0r1_cli_coverage.py and fixtures/m0r1-cli-*.
You are not alone; preserve others. Python stdlib; author static/syntax only.
Root executes tests/controllers. Never invoke application capture.

Companion fixes62 NEW cases:39help then23invalid. Combine with7 accepted help
from immutable prior observation for46 paths (45canonical+update alias). Complete
matrix covers121 local parameters, print-logs, built-ins, usages, positional
requiredness/variadic markers, types, aliases, choices, child commands and hidden
exclusions. Local rows are not inherited. FLAGS exists only with visible local
flags; ARGUMENTS iff positionals; SUBCOMMANDS iff children. All require DESCRIPTION,
USAGE, GLOBAL FLAGS with content. Bool rows omit types. Compare exact normalized
usage; whole upgrade/update help equivalent after layout normalization.

Options/types/aliases must match own FLAGS row, not GLOBAL FLAGS. Aliases are
case-sensitive: API --header requires -H, global -h is insufficient. Preserve whole
choice boundaries (npm/pnpm), standalone aliases (--completions is not -c), syntax
markers and section association. Normalize ALL multiword layout whitespace and
recognize standalone headings. Fixed invalids exit1, corresponding conditional help
stdout plus related ERROR(S) stderr with named option/argument, value/count and
reason. Inline days=-1 tests nonnegative schema; old separate -1 is lexical.

Root inputs OPENCODE_M0R1_CLI_REPORT new run; OPENCODE_M0R1_CLI_PREFLIGHT_REPORT;
OPENCODE_M0R1_CLI_ACCEPTED_REPORT historical capture SHA256
6b7f91014ddae6002d325b317de1661f3925568963337d0c089d316029323faf.
OPENCODE_REPO/OPENCODE_BUN identify public controller path
<OPENCODE_REPO>/rust/tools/probe-cli-coverage.ts. Baseline env remains
OPENCODE_M0L_BASELINE_ROOT. Positive preflight requires explicit root opt-in
OPENCODE_M0R1_CLI_ALLOW_PREFLIGHT=1. Missing qualification observations fail, no skips.
Independent negative argument tests need no reports. Exact public CLI/errors/schema
follow companion; no output option, caller cases or arbitrary argv.

Freeze portable fixtures from public matrix BEFORE new application capture; do not
read new observations while authoring. Test realistic positive documents and
isolated mutations for each matrix dimension, conditional sections, ordered usage,
argument syntax, local types/aliases, hidden flags, choices, alias equivalence and
all invalid classes. Root may mutate public observations as inputs, never oracle.

Root from rust/: PYTHONPATH=e2e python3 -m unittest -v test_m0r1_cli_coverage.
Shared changes require root's fresh original28-case capture regression plus original
8 controller/11 adjudication tests. Preserve historical data/raw unproven values.
No handler, positive-boundary, config/env/default, global-action, platform or Rust
parity claim. Coordinator owns durable qualification and provenance report.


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
