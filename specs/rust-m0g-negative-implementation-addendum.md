# Implementation addendum v1.2 — M0G negative operations

Task M0G-execution-restart-baseline. Supplements paired v1.0; stable
subrequirements M0G06.N1–N3. Positive corpus and original scope unchanged.

Invocation (all paths absolute):
```
REAL_BUN --no-env-file rust/tools/run-execution-corpus.ts --baseline-root BASELINE --bun FIXTURE --case G01 --output OUTPUT
```
Tester owns fixture source exclusively under rust/e2e/fixtures/m0g-execution/**
and assertions in the dedicated test file. Root prepares executable runtime copies,
manifests and baseline variants, resets fixtures and runs application validation.
No private-frame parsing, output rewriting, business-logic replacement, source/DB
modification, new application hooks or new corpus options.

Fixture copies embed absolute genuine-Bun/ledger paths because child environments
may omit test variables. Transparently forward arguments, environment and streams;
preserve real child exit status except the intentionally interrupted invocation.
Manifest records real/fixture executable paths/hashes, ledger paths and reset steps.
Ledger records unique invocation token, role, PID/process start identity, monotonic
timestamps and actual exit/signal. Verify current identity before signalling;
historical exit records alone do not prove termination. Reset only absent processes.

M0G06.N1: match exact version args ["--no-env-file","--version"]. Execute and
reap genuine Bun with unchanged streams, then keep wrapper and an owned inert
descendant alive until terminated. Other args forward normally. Startup75s,
teardown10s, external watchdog95s. Expect exit1, empty stdout, sanitized failure,
unchanged sentinel OUTPUT, no publication temporaries, complete process-tree stop.
Reaching watchdog fails validation and requires owned-tree cleanup; it is not proof
of the application's timeout.

M0G06.N2: version forwards normally. Once per reset, launch first non-version
genuine Bun child unchanged, immediately SIGKILL/reap it and exit nonzero. Later
invocations forward normally. Expect bootstrap rejection, exit1, empty stdout,
preserved sentinel OUTPUT and removal/termination of owned resources. This is
bootstrap interruption, not post-admission or CASE_ABORTED qualification.

M0G06.N3: forward real execution unchanged. After each non-version child exits,
validate inherited OPENCODE_TEST_HOME is absolute, existing nonsymlink directory,
owned by current UID, canonical descendant of an owned /tmp/execution-corpus-*
tree, distinct from ledger/output paths. Record absolute path and original mode,
then chmod ONLY that directory to000 before preserving genuine child exit/streams.
Never edit directory contents or inspect executable output.

Root must first verify ordinary-user permissions actually prevent genuine Bun
recursive removal of an owned nonempty000 directory. If unsupported, report
unavailable fixture environment, not successful coverage. Root control already
recorded UID1000, Bun rm EACCES, restored/removed state in main workspace
rust/target/qualification/m0g-cleanup-capability-control-r1.json.

N3 expects completed G01 clauses pass, overall fail/exit1, CLEANUP_FAILED,
cleanup.state_removed:false and false corresponding path removal evidence.
Other flags remain factual. Requested output equals stdout. After runner exits,
root restores recorded modes shallowest-first and removes leftover owned state,
without changing the report.

Test-only config variables (not application options): OPENCODE_M0G_REAL_BUN,
OPENCODE_M0G_BASELINE_ROOT, OPENCODE_M0G_HANG_BUN,
OPENCODE_M0G_INTERRUPTED_BUN, OPENCODE_M0G_CLEANUP_BUN,
OPENCODE_M0G_FAILURE_MANIFEST. Existing public test paths/Bun configuration also
remain valid. Root supplies manifest/runtime copies; tester returns fixture build
operation details and plan before authoring. Root runs app tests; author AST only.

Full genuine corpus, independent suite, focused strict checks, canonical check and
final review remain required. M0G does not close whole M0 or implement Rust parity.
