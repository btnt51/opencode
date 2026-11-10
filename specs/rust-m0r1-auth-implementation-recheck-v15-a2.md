# Private technical recheck v1.5-A2

Analyst read-only recheck after two failing synthetic rounds, AUTH06-ANCESTRY.
Both failures are synthetic fixture defects, not essential contract ambiguities.

The direct cycle example omits its starting child from the generation lookup;
missing intermediate is a valid rejection. Include every cycle generation to
isolate cycle diagnostics. No diagnostic precedence is promised for multi-defect
evidence. The positive multilevel cleanup example omits both owner references on
the intermediate descendant. Every auxiliary, including intermediate nodes,
requires exactly one valid owner reference. The cycle variant requires it too.

Keep generation-aware ancestry and per-auxiliary validation. Correct only owned
test examples; production and frozen normative expectations stay unchanged. No
capture rerun is indicated. Root reruns focused and required suite checks.

Paired public clarification: m0r1-auth-tester-clarification-v15-a2.md.
