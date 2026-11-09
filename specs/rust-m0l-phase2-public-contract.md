# Public contract v1.3 — M0L phase 2

Task M0L-P2; requirements M0L09–13. Phase-1 public contract v1.6 remains binding.
Existing exact 28 IDs/argv are specified there. Expectations are portable public
criteria, never captured-output snapshots. Root input OPENCODE_M0L_PHASE2_REPORT
must hash to 6b7f91014ddae6002d325b317de1661f3925568963337d0c089d316029323faf.
Missing or wrong input fails qualification, without skips.

Seven help-* cases: exit0, stdout structured DESCRIPTION/USAGE/FLAGS/GLOBAL FLAGS,
empty stderr. Other cases: exit1, corresponding command help stdout and ERROR or
ERRORS diagnostics stderr. All cases require UTF-8, no ANSI escapes, no signal,
timeout or output limit, and correct command identity. Alignment whitespace is
immaterial; meaningful sections, options, values and reasons are mandatory.

## Help matrix

- help-root: opencode, optional directory; standalone/server/auto/continue/session/
  prompt; -c/-s. All root commands: upgrade/update, uninstall, acp, api, debug,
  auth, mcp, plugin, models, stats, mini, run, session, service, reload, pair, serve.
- help-upgrade and help-update: canonical upgrade usage, optional target, method
  -m, choices curl/npm/pnpm/bun/yarn/vp/brew. Their help must be equivalent.
- help-run: optional variadic message; standalone/server/continue/session/fork/
  model/agent/format/file/title/thinking/auto; -c/-s/-m/-f; formats default/json.
- help-stats: standalone/server/days/year/all/project/models/tools/cost/full/limit/json.
- help-session-list: standalone/server/max-count -n, format table/json.
- help-pair: URL option advertising HTTP(S).
- Every help includes help -h, version -v, wizard/completions/log-level/print-logs.
  Hidden yolo/dangerously-skip-permissions options must not appear.

## Invalid diagnostic matrix (stderr)

- root-unknown-flag: unrecognized --m0l-invalid-option in command opencode.
- root-missing-session and pair-missing-url: missing session/url value; string expected.
- upgrade-invalid-method and update-invalid-method: invalid method m0l-invalid;
  all seven choices curl/npm/pnpm/bun/yarn/vp/brew.
- upgrade-missing-method: missing method value and seven choices.
- run-invalid-format: invalid format m0l-invalid, expected default/json.
- stats-negative-days: BOTH missing days value/integer expected AND unrecognized
  -1 in opencode stats. This does not qualify the days schema predicate.
- stats-zero-limit and session-list-zero-max: invalid limit/max-count value 0,
  minimum1.
- stats-low-year and stats-high-year: invalid year1969/10000; inclusive1970–9999.
- stats-noninteger-limit: invalid abc; finite numeric representation expected.
- session-list-invalid-format: invalid format m0l-invalid; table/json expected.
- session-delete-missing-id and session-import-missing-file: missing required
  positional sessionID/file.
- pair-malformed-url, pair-invalid-scheme, pair-credentials, pair-query,
  pair-fragment: reject exact supplied value, require HTTP(S) without credentials,
  query parameters or fragment. Values are the exact phase-1 argv.

## Ownership and validation

Expected fixture rows: exact ID/argv, declaration owner, expected exit, help and
diagnostic criteria. No output snapshots. Owner IDs cli:$,cli:upgrade (also update),
cli:run,cli:stats,cli:session/list,cli:session/delete,cli:session/import,cli:pair.
Raw phase-1 flags remain unproven; passing qualifies selected reference profile
only, never Rust counterpart or full CLI/M0. Root qualification report binds all
inputs/fixture/test revision and records 28 ordered criterion/discrepancy results.

Tests must accept valid synthetic examples and reject mutations: missing cases,
wrong exit/stream/command/choices/bounds/URL reason, alias divergence, and either
missing negative-days diagnostic. Public report fixture input is audited to contain
help/validation text without private tracebacks. Root owns all runtime execution.


## Public matching clarification v1.1

All cases, exits, streams, hashes, ownership and operations remain unchanged.
ERROR/ERRORS must be standalone stderr section headings (whitespace allowed), not
forbidden words throughout help. Help legitimately contains the error log-level.
Hidden exclusions apply only to --yolo and --dangerously-skip-permissions spellings.
Every update alias case has canonical upgrade help; do not require update text.
Pair help advertises HTTP(S), without requiring literal http:// or https:// examples.

Diagnostics must relate error class, affected flag/argument, supplied value (when
present) and constraint in the same diagnostic statement. Unordered token bags do
not suffice. Missing values use 'Missing value for flag --NAME. Expected: TYPE';
method expects its seven choices. Invalid values use 'Invalid value for flag
--NAME', exact quoted value and expected reason. Zero limit/max-count expresses
'greater than or equal to 1'; year1969/10000 expresses 'between 1970 and 9999'.
Noninteger abc identifies --limit and finite numeric representation. URL errors
identify --url, exact value, HTTP(S) and absence of credentials/query/fragment.
Required positional errors identify 'Missing required argument' and sessionID/file.
Negative-days requires BOTH missing --days/integer AND unrecognized -1 for opencode
stats. 'year196919709999' is insufficient even with an error heading.

Help checks require actual --named-option spellings and standalone short aliases;
--completions cannot satisfy -c. Choice values are distinct whole tokens; pnpm cannot
satisfy npm. Mutations remove/corrupt one option, alias, choice or diagnostic reason
while preserving other content/headings. Root may mutate captured public observations
as test INPUT, never as the expectation oracle. Expectations remain independently
public-contract-derived; no captured-output snapshots. Preserve all prior criteria.


## Public help structure clarification v1.2

Existing M0L09–13, all28 cases, input SHA, owners, operations and scope unchanged.
All seven help cases require standalone DESCRIPTION, USAGE, FLAGS and GLOBAL FLAGS
headings, each with nonempty content. Permit indentation and repeated horizontal
whitespace, including GLOBAL  FLAGS. Incidental inline USAGE is not a section.
ARGUMENTS and SUBCOMMANDS sections may occur between required sections.

Collapse layout whitespace WITHIN the extracted USAGE section and compare its
complete content to the appropriate canonical syntax:

| Owner/help | Exact usage after whitespace normalization |
| --- | --- |
| root | opencode <subcommand> [flags] [<directory>] |
| upgrade or update | opencode upgrade [flags] [<target>] |
| run | opencode run [flags] [<message...>] |
| stats | opencode stats [flags] |
| session list | opencode session list [flags] |
| pair | opencode pair [flags] |
| session delete | opencode session delete [flags] <sessionID> |
| session import | opencode session import [flags] <file> |

Apply corresponding usage to invalid stdout too. No extra, reordered or missing
command words or argument markers. A wrap between session and list passes. Directory
and target optional, message optional/variadic, sessionID/file required; bracket or
ellipsis changes fail. Source framework confirms this public syntax independently.

Upgrade/update help documents must be equal after collapsing layout whitespace
across each entire document, AND pass individual criteria. Adding an option only
to one alias fails. Positive fixtures must contain all required sections/content.
Mutations independently remove headings/content, make USAGE incidental prose,
reorder/insert commands, change positional optionality/variadic markers, or add
one-sided alias content. Include valid heading-spacing and wrapped-path variants;
preserve all earlier option, alias, choice, diagnostic and negative-days checks.


## Public help consistency clarification v1.3

M0L09–13, all28 cases, hashes, scope, ownership and operations unchanged.
Pinned framework uses the same help-document mechanism for help and invalid calls.
Therefore ALL 28 stdout help documents require actual nonempty DESCRIPTION, USAGE,
FLAGS and GLOBAL FLAGS sections, including the 21 invalid cases. Exact usage and
related diagnostics supplement earlier help checks; they do not replace them.

Layout-whitespace normalization applies to EVERY multiword help criterion, including
text outside USAGE. Wrapping or doubling spaces in ALL occurrences of session list
must pass when token order/meaning are unchanged. Heading detection remains
standalone; horizontal spacing between heading words is allowed. Preserve option/
short-alias boundaries, argument punctuation and exact supplied diagnostic values.

Positive mutations vary every occurrence of a multiword phrase. Negative mutations
remove each required section/content from invalid stdout while keeping valid usage
and stderr; each must fail. No production or expected-behavior change is authorized.
