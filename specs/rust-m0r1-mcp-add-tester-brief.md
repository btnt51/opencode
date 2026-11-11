# TESTER BRIEF v1.0.1 — M0.04: mcp add reference

Plan first. Own ONLY C/rust/e2e/tests/cli-mcp/test_mcp_add.py; read existing ownedtests/publiccompanions only, never production.

Runtime: supplied immutable P and approved CLI bunfig/tsconfig in cwd, dependency projection B/packages/cli/node_modules. ActualHOME; owned OPENCODE_TEST_HOME/XDG/TMPDIR/OPENCODE_CONFIG_DIR; disable updates/modelsfetch, omit credentials/unrelatedenv. Public e/f testerbriefs in C/specs/rust-m0r1-root-tui-{e,f}-tester-brief.md normative sourcepreflight/isolation/streampreservation companions. No server/PTY.

Five groups:

MCPADD01 local/newfile:
P mcp add owned --env FIRST=one --env SECOND=two -- rooti-command --own-flag operand
No existing candidates => cwd/opencode.json parsed:
{"mcp":{"servers":{"owned":{"type":"local","command":["rooti-command","--own-flag","operand"],"environment":{"FIRST":"one","SECOND":"two"}}}}}
Executable need not exist.

MCPADD02 remote/overwrite:
P mcp add owned --url http://127.0.0.1:PORT/mcp --header X-First=one --header X-Second=two
Same entry exactly {type:remote,url:URL,headers:{X-First:one,X-Second:two}}; old command/environment absent. No endpointrequest required.

MCPADD03 priority: preseed distinguishable unrelated JSONC content in allfour candidates. Repeat simple remoteadd, removing prior selected candidate eachphase. Only selected file changes; preserve unrelated values/comments. Order cwd/opencode.json, cwd/opencode.jsonc, cwd/.opencode/opencode.json, cwd/.opencode/opencode.jsonc.

MCPADD04 global: P mcp add global-owned --global --url URL => owned OPENCODE_CONFIG_DIR/opencode.json when global directory has no candidates. Project unchanged.

Success exit0/emptystderr/stdout exact MCP server "NAME" added to ABS_PATH+LF onLinux. Compare parsedconfig and retain exactbytes.

MCPADD05 fivefailures, unchangedconfig bytes:
- nameonly: Provide either --url <url> or a command after --
- URL+command: same followed by , not both
- --url not-a-url: Invalid URL: not-a-url
- URL+validenv: --env is only valid for local MCP servers
- command+validheader: --header is only valid for remote MCP servers

CAPTURE GATE: coordinator first supplies initial publiccapture settling exactfailure stdout/stderr/exit AND repeatedoptions. Don't invent formatting/finalassertions before publicclarification. Logicaldiagnostics above not exactbytestreams yet.

MCPADD01–05 required. Retain all streams/outcomes/argv/timing/before-after bytes (failuretoo),30s perinvocation. Reuse acceptedparsercases. Root runs runtimechecks/review. Unproven generaloptionvariants explicitlydeferred, not wholecell accepted.

## v1.0.1 — settled public oracles and normative IDs

Initial capture settles the gate, not final acceptance. Normative IDs shared by BOTH briefs: MCPADD01 local/new; MCPADD02 remoteoverwrite; MCPADD03 projectpriority; MCPADD04 global/isolation; MCPADD05 fivesemanticfailures/configpreservation; MCPADD06 evidence/cleanup/checks. Supersedes earlier inconsistent ID mapping; scope unchanged: fivegroups,12CLIinvocations.

Both distinct repeated --env entries retained; command array exact. Both distinct repeated --header entries retained; remoteoverwrite removes obsolete localfields. Success exit0/emptystderr/exact documented stdout+LF. Eachsemanticfailure exit1/emptystdout/configbytesunchanged; stderr contains exact line Error: LOGICAL_MESSAGE fromv1.0.0. Don't assert complete stderr bytes or publish frameworkdiagnostics. Rawstderr retained privately/hash-bound.

JSONC testoperation: approved Bun exposes public Bun.JSONC.parse(text), capability verified by coordinator. Parse snapshots using it; parser stdout is testdata, not CLIresult. Preserve originalbytes for unchangedfile/comment assertions. No production parser/source access or newdependencies. All other scope/runtime/focusedchecks unchanged; no unresolvedoracle remains.
