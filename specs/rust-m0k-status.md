# M0K CLI declarations — status

Accepted2026-11-09 for M0K01–06 declaration boundary.
Final evidence review CLEAR; all findings resolved.

Independent suite9/9PASS22.165s, no skips. Strict/lint,newcheck,existingfour
artifact checks and canonical Bun check35/35 pass,source/control hashes stable.
Rootdefault-write probe from outsidecwd is silent0/sameartifactbytes; default
read-onlycheck is covered. Evidence under main workspace rust/target/qualification:
m0k-independent-final-r2.log/.exit.json,m0k-static-final-r1.log/.exit.json,
m0k-default-write-r1.proof.json and m0k-qualification-final-r1.json.
Paired [implementation](rust-m0k-implementation-brief.md) and
[public tester](rust-m0k-tester-brief.md) briefs share
[public contract v1.2](rust-m0k-public-contract.md).

New standalone rust/tools/generate-cli.ts produces rust/baseline.cli.json from
immutable Git3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, exactly nine source blobs.
It does not import application code or execute services/handlers/providers.

There are45 command nodes,121 local parameters (93flags/28arguments),oneglobal
PrintLogs and44 ordered child edges (7nonleaf/38leaves). Every name,alias,choice,
modifier,description,schema,transform and source reference is declaration data.
47 explicit defaults and57 optional modifiers remain distinct; help-only200/100
are not parser defaults. Root name and pair URL transform are explicitly dynamic.

The independent matrix was supplied before successful producer output. Factual
corrigendum corrected globalPrintLogs source to commands/commands.ts:7;v1.2 adds
orderedchildren while retaining lexically sorted commandrecords. Reviewer
independently checked all45nodes/122parameters including global,everydescription/
source/modifier and nineblobbindings against pinned Git with zero mismatches.
Initial independent r1 failed two test expectations: integer key/name spelling
and rejection of local substitutions. Analyst rechecked the public contract;
only tests changed, old failure retained, no production mismatch was found. Shared workspace is not strict source isolation.

Scoped strict/lint,newcheck,all four previous artifact checks and canonical Bun
check35/35 pass. Existingnine accepted files remain byte-identical;954 IDs and
4773 registry unresolved records stay unchanged. Shared target CLI -> Rust CLI,M6;
per-capability scenario/status qualification remains open.

M0L unchanged-entrypoint help/argument-error baseline is IMMEDIATELY NEXT. It
must verify actual isolation with OPENCODE_TEST_HOME/XDG/tempCWD and preserved
HOME before execution, deny network, clear provider/telemetry/askpass inputs,
disable dotenv and bound processes. Start with help and invalid inputs only;
never valid handler-reaching calls or reconstructed/empty-handler substitutes.
No CLI runtime error, rendering, handler or framework behavior is qualified here.
Full M0/M2/M3 and the original plugin/legacy/platform/data/security scope stay open.
