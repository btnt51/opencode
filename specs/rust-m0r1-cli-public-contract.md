# Public contract v1.4 — M0-R1 CLI coverage

Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Declaration artifact SHA256
6f1e5b20ed261b5af5585c876cd4711507300ff04d7700726c47b98530464415.
Task M0-R1-CLI, R1C01–06. Existing M0L v1.6 public transport remains normative
except task, fixed cases, limitations and script usage below.

CLI: <BUN> --no-env-file ABS/probe-cli-coverage.ts --preflight|--run.
Exactly one mode. Invalid/missing/duplicate/combined args: exit2, empty stdout,
exact stderr usage: probe-cli-coverage.ts --preflight|--run followed by LF.
Valid modes canonical JSON/empty stderr; exit0 complete,1 blocked/incomplete.
Config remains controller-only OPENCODE_M0L_BASELINE_ROOT. No output option or
external case/payload override. Top fields/order/modes/failure precedence, verified
identity114 dependencies/startup profile, twelve controls,16 envnames, bounds,
fresh state and cleanup follow M0L. schema_version1; task M0-R1-CLI.
Exactly62 run cases below:39help then23invalid; preflight no application cases.
All raw qualifications unproven. Exact ordered limitations:
raw_capture_only
semantic_adjudication_required
thirdparty_transitive_file_content_not_fully_qualified
handler_config_environment_and_positive_boundaries_open
rust_cli_parity_unqualified
full_m0_remains_open

## Case order and help inventory

$ is root, argv ["--help"]. Other help argv is command path words plus --help.
ID help-root or help- plus hyphen-joined words. New help order is direct lexical
order of slash-joined canonical paths, excluding SIX already accepted canonical
paths: $,upgrade,run,stats,session/list,pair. This yields39 new help cases. Reuse
accepted help-update for sole alias, alongside those six;39+7=46. Owners cli:$ or
cli: followed by slash-joined CANONICAL path; update owner cli:upgrade.

B boolean, S string, I integer, C choice, K key=value. Parenthesized letter is
case-sensitive short alias. Every --name is a flag; <name> required positional,
[<name>] optional, [<name...>] optionalvariadic, <name...> requiredvariadic.
SERVER=--standalone:B,--server:S. PERMISSION=--auto:B,--yolo:B(hidden),
--dangerously-skip-permissions:B(hidden). Hidden entries counted but not rendered.

| Canonical path | Exact local parameter kinds |
| --- | --- |
| $ | SERVER,PERMISSION,[<directory>]:S,--continue:B(c),--session:S(s),--prompt:S |
| upgrade | [<target>]:S,--method:C(m) |
| uninstall | --keep-config:B(c),--keep-data:B(d),--dry-run:B,--force:B(f) |
| acp | none |
| api | SERVER,<operation \| method path...>:S,--data:S(d),--header:S(H),--param:K |
| debug | none |
| debug agents | none |
| debug config | none |
| debug paths | [<name>]:C |
| auth | none |
| auth list | SERVER,--format:C |
| auth login | SERVER,[<target>]:S,--method:S,--answer:S |
| auth logout | SERVER,[<target>]:S,[<credential>]:S |
| auth switch | SERVER,[<target>]:S,[<credential>]:S |
| mcp | none |
| mcp list | none |
| mcp add | <name>:S,[<command...>]:S,--url:S,--header:K,--env:K,--global:B |
| mcp auth | <name>:S |
| mcp logout | <name>:S |
| plugin | none |
| plugin list | --builtin:B |
| plugin add | <package>:S |
| plugin check | [<target>]:S |
| plugin update | [<target>]:S |
| plugin remove | <package>:S |
| models | SERVER |
| stats | SERVER,--days:I,--year:I,--all:B,--project:S,--models:B,--tools:B,--cost:B,--full:B,--limit:I,--json:B |
| mini | SERVER,--continue:B(c),--session:S(s),--fork:B,--replay:B,--replay-limit:I,--model:S(m),--agent:S,--prompt:S,--demo:B(hidden) |
| run | SERVER,[<message...>]:S,--continue:B(c),--session:S(s),--fork:B,--model:S(m),--agent:S,--format:C,--file:S(f),--title:S,--thinking:B,PERMISSION |
| session | none |
| session list | SERVER,--max-count:I(n),--format:C |
| session delete | SERVER,<sessionID>:S |
| session export | SERVER,[<session>]:S,--sanitize:B |
| session import | SERVER,<file>:S,--directory:S |
| service | none |
| service start | none |
| service restart | none |
| service status | none |
| service stop | none |
| service get | [<key>]:S,[<name>]:S |
| service set | <key>:S,<value>:S,[<env-value>]:S |
| service unset | <key>:S,[<name>]:S |
| reload | SERVER |
| pair | --url:S |
| serve | --hostname:S,--port:I,--cors:S,--service:B,--stdio:B |

Every help exits0, empty stderr, no operational failures. Exact normalized usage:
opencode + canonical words + <subcommand> iff children + [flags] + positional
syntax in matrix order. Required <name>, optional [<name>], optional variadic
[<name...>], required variadic <name...>. API uses <operation | method path...>.

ARGUMENTS iff positionals, rows name/type/optional indication when applicable.
FLAGS iff visible locals. Exact names, short aliases and nonboolean type labels
string/integer/choice/key=value; boolean rows omit type. Hidden options absent.
Rows associate local spelling/type/alias with the SAME local FLAGS row; GLOBAL
FLAGS cannot satisfy them. Aliases case-sensitive: API -H differs from global -h.
Local flags not inherited into descendant FLAGS. SUBCOMMANDS iff children; list
only direct children, with upgrade's update alias. No other command aliases.
All documents require nonempty DESCRIPTION,USAGE,GLOBAL FLAGS. Headings standalone;
layout whitespace normalization applies consistently to all multiword criteria.

Global flags: help:B(h),version:B(v),wizard:B,completions,log-level,print-logs:B.
Completions advertises bash/zsh/fish/sh; log-level advertises
all/trace/debug/info/warn/warning/error/fatal/none. Whole distinct tokens required.
Choices upgrade.method curl/npm/pnpm/bun/yarn/vp/brew; auth-list.format and
run.format default/json; session-list.format table/json. Debug paths name is
choice argument db/home/data/config/cache/state/tmp/bin/log/repos; choice suffix
need not print on argument row. Mini replay-limit help annotation200 and session
list max-count100 describe help, NOT parser-default qualification. Upgrade/update
entire help documents equal after layout-whitespace normalization.

## Additional invalid cases (exact order)

| ID | argv | Required rejection |
| --- | --- | --- |
| api-missing-request | ["api"] | argument operation \| method path, "0 values", at least1 value |
| mcp-add-missing-name | ["mcp","add"] | missing required argument name |
| mcp-auth-missing-name | ["mcp","auth"] | missing required argument name |
| mcp-logout-missing-name | ["mcp","logout"] | missing required argument name |
| plugin-add-missing-package | ["plugin","add"] | missing required argument package |
| plugin-remove-missing-package | ["plugin","remove"] | missing required argument package |
| service-set-missing-key | ["service","set"] | missing required argument key |
| service-set-missing-value | ["service","set","m0r1"] | missing required argument value |
| service-unset-missing-key | ["service","unset"] | missing required argument key |
| auth-list-invalid-format | ["auth","list","--format","m0r1-invalid"] | invalid format, default/json |
| debug-paths-invalid-name | ["debug","paths","m0r1-invalid"] | invalid argument name, all10 choices |
| mini-invalid-replay-limit | ["mini","--replay-limit","abc"] | replay-limit "abc", finite-number representation |
| serve-invalid-port | ["serve","--port","abc"] | port "abc", finite-number representation |
| stats-inline-negative-days | ["stats","--days=-1"] | days "-1", greater than or equal to0, no unknown -1 flag |
| serve-empty-cors | ["serve","--cors="] | cors nonempty-string schema, not lexical missing value |
| api-invalid-param | ["api","GET","/m0r1","--param","m0r1-invalid"] | param key=value format |
| mcp-add-invalid-header | ["mcp","add","m0r1","--header","m0r1-invalid"] | header key=value format |
| mcp-add-invalid-env | ["mcp","add","m0r1","--env","m0r1-invalid"] | env key=value format |
| api-header-overflow | ["api","GET","/m0r1"] +101 repetitions["--header","m0r1"] | header "101 occurrences", at most100 values |
| auth-answer-overflow | ["auth","login"] +101 repetitions["--answer","m0r1"] | answer "101 occurrences", at most100 values |
| run-file-overflow | ["run"] +101 repetitions["--file","m0r1"] | file "101 occurrences", at most100 values |
| root-invalid-auto | ["--auto=m0r1-invalid"] | auto boolean expectation |
| api-request-overflow | ["api","GET","/m0r1","m0r1-extra"] | unexpected positional argument "m0r1-extra" |

Invalids exit1; corresponding CONDITIONAL help stdout, related stderr ERROR(S)
heading, affected flag/argument, exact value/count and semantic reason. Preserve
ordered usage, option/value/reason relationships, short-alias/choice boundaries.
No signals/timeouts/limits. No valid handler/model/provider/install/service action.

## Operations, provenance and remaining obligations

Root supplies OPENCODE_M0R1_CLI_REPORT RUN, OPENCODE_M0R1_CLI_PREFLIGHT_REPORT,
OPENCODE_M0R1_CLI_ACCEPTED_REPORT original capture SHA256
6b7f91014ddae6002d325b317de1661f3925568963337d0c089d316029323faf.
Positive preflight only OPENCODE_M0R1_CLI_ALLOW_PREFLIGHT=1. Missing qualification
inputs fail/no skips; negative-argument checks may run independently. Do not invoke
application capture from tests. Freeze39help+23invalid expectations before capture.

Shared production changes require root's FRESH original28-case controller capture
regression and adjudication, plus original8 controller and11 adjudication tests.
Historical replay is insufficient; preserve old6b7 observation as separate history.

Ledger: accepted7help+21invalid; new39help+23invalid; combined46help/44invalid.
Account for all45canonical nodes/solealias/121localparams/declaredglobalprint-logs.
Open: valid handlers, positive numeric/URL/schema boundaries, permitted cardinalities,
config/env/default behavior, global actions other than help, other platforms and
Rust parity. Raw observation qualifications remain unproven; final qualification
is separate and scope-bound. Coordinator report records all input/code/fixture/
test/controller/declaration hashes and ordered judgments, with no status inflation.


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


## Public clarification v1.3

This appendix supersedes conflicting v1.2 matching rules. R1C01–06, 45 canonical
commands, 121 local parameters, 62 new cases, ownership, hashes, containment and
qualification boundaries remain unchanged. Production remains unchanged.

The accepted input is the immutable complete original 28-case report at its
required SHA. Validate its inventory against the inherited original contract,
then select the seven help cases by ID. Root first checks the repaired oracle
against those seven observations; expectations must not be derived from captures.
Freeze corrected expectations before any new 62-case capture.

### Layout and declarations

Recognize standalone headings and logical table rows before normalizing layout
whitespace. `GLOBAL  FLAGS` is `GLOBAL FLAGS`; `ERROR` and `ERRORS` are valid
standalone diagnostic headings. Inline heading words are prose.

Rows have declaration and description columns. Option references in descriptions
are not declarations. Accept either alias placement in the same declaration:

```text
FLAGS
  --header, -H string       Request header
  -d, --data string         Request body; combine with --header
```

A wrapped description stays with its declaration. Alias/type text only in another
row or description cannot satisfy the declaration. Boolean declaration columns
omit types; type words in descriptions do not make booleans typed.

Arguments include actual names and variadic suffixes. These illustrate separate
command layouts, not a complete help document:

```text
ARGUMENTS
  operation | method path... string    Request operation
  command... string                    Command arguments (optional)
```

Require exact argument inventories, including rejection of unknown extra rows;
preserve optionality and variadic syntax. Subcommand aliases share a declaration:

```text
SUBCOMMANDS
  upgrade, update    Upgrade opencode
```

Require the exact direct-child inventory and sole alias relationship, without
requiring two physical rows. Do not impose unspecified row or choice-display
ordering; exact ordered USAGE remains mandatory.

Hidden --yolo, --dangerously-skip-permissions and applicable --demo spellings must
be absent from the entire relevant help document, using exact option boundaries.
Mini --replay-limit must advertise `default: 200`, and session-list --max-count
`default: 100`, associated with their own rows. These are help annotations, not
qualified runtime defaults.

### Diagnostics

Require error class, subject, supplied value/count and constraint in the SAME
logical diagnostic statement, allowing wrapping. Unrelated statements cannot
collectively satisfy a case. Public rendering examples:

```text
ERROR
  Missing required argument: name
```

```text
ERROR
  Invalid value for flag --header: "101 occurrences".
  Expected: at most 100 values
```

```text
ERROR
  Invalid value for argument <operation | method path>: "0 values".
  Expected: at least 1 value
```

API extra positional rejection requires `Unexpected positional argument:
"m0r1-extra"`; it does not require the variadic argument's declared name.

For --cors= accept the renderer's empty-value wording `Missing value for flag
--cors. Expected: ...` with the nonempty-string schema reason. Generic lexical
Expected:string is insufficient; the words Missing value alone do not distinguish
these classes. Preserve all other case-specific reasons, exact values/counts and
token boundaries, and distinguish inline days schema failure from lexer failure.

### Transport

Complete run requires exactly62 ordered cases. Preflight and blocked contain no
cases. Incomplete capture may retain the ordered attempted prefix including the
failed capture; cleanup failure may follow all cases. internal_error alone does
not determine blocked versus incomplete: use execution phase/available evidence.

Retain inherited guards: null dependency versions only for verified versionless
workspace packages with contained entries; official preload/config identities;
required application mounts during run and their absence during harmless
preflight; no broad host checkout exposure or external cleanup targets. Complete
cleanup covers acquired projection/case backing paths and observed process
identities. Empty arrays are valid only if corresponding resources were not
acquired; they cannot prove a completed resource-acquiring run. No invented exact
process/path counts.

Tester owns only the existing authorized new module/fixtures. Add realistic
positive layouts and isolated negative mutations for row/description associations,
extra arguments, hidden spellings, aliases/types, annotations, related diagnostics
and status-dependent transport. Root alone executes runtime; missing new reports
still fail qualification. Preserve fresh original28 regression and original8/11
suite requirements. No handler/fullCLI/Rust/M0 qualification claim.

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
