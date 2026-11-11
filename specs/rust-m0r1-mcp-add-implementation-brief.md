# IMPLEMENTATION BRIEF v1.0.1 — M0.04: mcp add reference

MCPADD01 local; MCPADD02 remote/overwrite; MCPADD03 projectpriority; MCPADD04 global; MCPADD05 errors/preservation; MCPADD06 evidence/checks.

Finite five groups, ownedroots only:
1. New project config: local command several operands, ownflag after --, two distinct --env entries.
2. Replace same name with remote URL/two distinct --header entries; no obsolete local fields retained.
3. Four ordered project candidates: opencode.json, opencode.jsonc, .opencode/opencode.json, .opencode/opencode.jsonc; progressively remove higherpriority fixture. Preserve comments/unrelated values.
4. --global writes owned OPENCODE_CONFIG_DIR, project unchanged.
5. Five semanticerrors: neithertransport, both URL/command, invalidURL, remote+env, local+header. Config bytes unchanged.
Accepted help/missingname/malformedheader/env reused.

Pinned handler edits JSONC mcp.servers[name]. Candidate priority above, absent creates opencode.json; global dir respects OPENCODE_CONFIG_DIR. Tokens after -- verbatim. Success stdout: MCP server "NAME" added to ABS_CONFIG_PATH +LF; empty stderr/exit0. Local {type:local,command:string[],environment?:Record}; remote {type:remote,url:string,headers?:Record}. No endpointcontact/commandexecution needed.

No production changes. Tester owns ONLY C/rust/e2e/tests/cli-mcp/test_mcp_add.py. Coordinator owns briefs/fixtureinputs/capture/qualification/matrix.

Essential coordinator capture gate: exact framework error rendering/channel/exit and repeated keyvalue acceptance must be publicly captured before final assertions. Logicalmessages in testerbrief. Capture not acceptance; analyst revises BOTH briefs if behavior differs.

Fivegroups required with settled oracles; raw before/after bytes and parsedconfig retained. Stdout/stderr/exit/elapsed/argv/runtimehashes on failures too. Root focusedtests/canonicalBun/AST/diff/cleanup/finalreview. EachCLI<=30s.

Bind exact uses to handler/sixparams, keep unproven empty/missing/negation/precedence/cardinality variants missing underM0.29. Platforms M0.30/.36; Rustparity M6.12. No models/services/TUI/auth/transportexecution. Accepted source-runtime reused exactly.

## v1.0.1 — settled public oracles and normative IDs

Initial capture settles the gate, not final acceptance. Normative IDs shared by BOTH briefs: MCPADD01 local/new; MCPADD02 remoteoverwrite; MCPADD03 projectpriority; MCPADD04 global/isolation; MCPADD05 fivesemanticfailures/configpreservation; MCPADD06 evidence/cleanup/checks. Supersedes earlier inconsistent ID mapping; scope unchanged: fivegroups,12CLIinvocations.

Both distinct repeated --env entries retained; command array exact. Both distinct repeated --header entries retained; remoteoverwrite removes obsolete localfields. Success exit0/emptystderr/exact documented stdout+LF. Eachsemanticfailure exit1/emptystdout/configbytesunchanged; stderr contains exact line Error: LOGICAL_MESSAGE fromv1.0.0. Don't assert complete stderr bytes or publish frameworkdiagnostics. Rawstderr retained privately/hash-bound.

JSONC testoperation: approved Bun exposes public Bun.JSONC.parse(text), capability verified by coordinator. Parse snapshots using it; parser stdout is testdata, not CLIresult. Preserve originalbytes for unchangedfile/comment assertions. No production parser/source access or newdependencies. All other scope/runtime/focusedchecks unchanged; no unresolvedoracle remains.
