# M4.07.c2 implementation brief v1.0.2

Deliver native parsed Bash permission resources before subprocess launch. M4.07 remains PARTIAL until c3 external-directory/worktree authorization; no sandbox claim.

- SHELLPERM01: Permit existing permission configuration with logical shell policy. Preserve trusted no-config behavior, foreground-only JSON API, valid Bash syntax including & followed by wait, separate pipes, UTF-8 streaming, process groups, timeout/cancellation and result encoding.
- SHELLPERM02: Use genuine Bash grammar parsing. Pin tree-sitter=0.25.10 and tree-sitter-bash=0.25.0. Port complete Original default Bash command-node traversal, direct-token selection and saved-prefix arity table. Preserve source-shaped quotes/redirections, nested commands, declarations and directory-changing-command handling. No whitespace/portable substitution or blanket rejection of ordinary grammar constructs.
- SHELLPERM03: Apply agent→Session rules and accepted whole-tool availability. Before launch authorize one shell request with ordered parsed command resources and save patterns; omit metadata. No parsed command means no shell request. Missing/non-directory workdir is checked after approval, matching Original ordering.
- SHELLPERM04: Reuse once/always/reject/feedback, configured-deny precedence, restart and future model content. Hidden malicious calls recover as unavailable. Exact errors in public corpus.
- SHELLPERM05: Provisional guards cover supplied workdir and statically recognized directory-changing targets, relative to invocation workdir. Reject lexical/canonical-ancestor escapes including outward symlinks before launch. No arbitrary external-file-argument/dynamic-directory detection or full external authorization claim.
- SHELLPERM06: Complete20-call corpus:18 paired internal calls and2 Native-only guards. Native first, then same Original Session/tool commands. Preserve observations/effects/correlation/independent cleanup and accepted shell regression.

Technical context: C HEAD6f9d50b77a. B pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, packages/core/src/shell/parse.ts and tool/plugin/shell.ts. Default parser walks all command nodes including unexecuted branches/substitutions. Directory commands contribute directories rather than shell resources. Request preserves save/resources order/duplicates. Extend shared Gate to accept explicit save patterns without changing existing callers. Parser analysis executes no shell. Root fetched both exact crates; transitive fetch/build pending.

Production writes ONLY rust/cli/Cargo.toml, rust/Cargo.lock, rust/cli/src/agent.rs, agent/logical.rs, agent/shell.rs, agent/permission.rs, new agent/shell_parse.rs. No JS executor/bridge parser, Protocol/API change or SDK generation. Preserve Form, TUI none guard, existing search gates. Not alone in workspace: preserve others' work. NEVER read/stage/delete protected rust/e2e/fixtures/native-instructions/baseline-observations.json; preserve unrelated tools pycache.

Tester owns only rust/e2e/tests/native-shell-permission/test_shell_permission.py. Do not edit tests/briefs/settings. Root runs all applications/builds/tests/Original/HTTP/OS/Git. Writer formatting/static only; tell Root when dependency manifests ready. Root requires fmt/clippy/Cargo tests, canonical Bun, six-case trusted shell regression and affected permission/search/Form checks, then final review. Public corpus and operation docs are normative.


## Amendment v1.0.1 — legacy unsupported-profile regression

SHELLPERM01 intentionally supports logical shell+permission-config. Preserve
the legacy negative startup guard using logical echo-once+permission-config,
which remains unsupported and must reject before READY. No production change.
A separately assigned tester may read/edit ONLY the obsolete startup profile
literal and matching manifest expectations in
rust/e2e/tests/native-permission/test_permission.py. Preserve every other
PERM01 assertion and the entire17-flow corpus; do not remove/weaken the guard.
Root runs the full file-permission suite in addition to c2 checks. Tester static
only. The new20-call c2 corpus and public behavior are unchanged.


## Amendment v1.0.2 — configured running cancellation evidence

Case16 approval ACK does not imply child launch. Wait for current call's
tool.started.pid AND tool.output stdout READY\n before interrupting.
Configured cancellation emits tool.aborted, not ordinary tool.completed.
Retained subprocess result is tool.aborted.output and correlated durable
tool row output. Require cancelled:true, preserve actual stdout/stderr and
exit/signal/timedOut/truncated facts. Durable row has status:"aborted",
isError:true, structured interruption error and exact canonical content:
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
No ordinary continuation. Keep owned descendant cleanup, no LATE marker and
fresh same-process NEXT_DONE. Do not parse cancellation output from model content.
Supersedes only case16's ambiguous result-encoding wording; trusted no-config
encoding, pipes and all20 calls unchanged. No production workaround required.
