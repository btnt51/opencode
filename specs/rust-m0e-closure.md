# M0E partial R3 admission qualification

Accepted 2026-11-09 for requirements M0E01–07 under public contract v1.2 and its
paired qualification briefs. This closes the immutable admission-corpus deliverable,
not full M0, full M2, V2 runtime equivalence or performance parity.

The pinned V2 baseline remains 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
All ten baseline cases/34 clauses execute through genuine authenticated HTTP,
persistent isolated SQLite and actual SDK/CLI initialization with strict loaded-
source provenance. They cover first-admission identity/payload/metadata/delivery,
synthetic/user conflicts, pending cancellation/order, queue/steer invisibility,
reopen and the explicitly retained event-log profile. C10 alone enables public
events.persist before admission and on reopen; default payload replay is not claimed.

Verified evidence in rust/target/qualification:

| Gate | Completed evidence |
| --- | --- |
| Independent suite | m0e-independent-suite-r4.log:9/9, exit0,1168.225s |
| Real baseline corpus | m0e-all-baseline-r2.json:34/34 clauses |
| Current release comparison | m0e-compare-compat-release-r1.json:20 pass/0 fail/14 explicitly blocked, expected exit3 |
| Four genuine benchmark lanes | m0e-benchmark-fixed-cache-r1.json; retained independent benchmark artifact |
| Retained M0B | m0e-retained-m0b-r1.log:7/7,577.356s |
| Canonical root check | consolidated-bun-check-r4.log:35/35,4.313s |
| Changed tools | Focused strict typechecks passed; final scoped review clear |

Artifact boundaries remain explicit. The independent suite uses frozen native
release a24c9766 and failure fixtures forwarding its actual replies to verify
honest reporting, including real failures. The supported20/14 comparison above uses the
corrected cancellation debug artifact1522d1bd. A separate complete comparison now
confirms the same20/14 split on recovery release4ff4939c, with no failures/errors,
all cleanup flags true and output file equal to stdout. Its provenance binds that
exact binary and current host; this result is not inferred from older artifacts.
Source/test freeze: m0e-full-suite-frozen-r5.json, code commits
a6cc73b65a and d7d325b817.

Negative checks verify dirty/extra/escaped sources, no-report errors, preserved old
outputs, atomic stdout/file equality, genuine operational failures, continued later
cases, cleanup failure without rewritten outcomes, owned process termination and
disposable state removal. Missing exit ledger entries after SIGKILL do not replace
actual process-identity checks. Fixtures remain opaque real-native passthroughs.
Benchmark uses separate per-lane caches, preserves warm-sample reuse and legacy
pretty JSON; one document does not mean one physical line.

Final independent evidence review found no unresolved M0E findings. Failed earlier
runs remain failed historical evidence. Runtime validation used isolated local
state and synthetic loopback providers, with no external model requests. Role
separation does not claim strict OS source isolation.

Remaining obligations include the14 declared native clauses and broader API/CLI,
plugins, providers/media, execution, Instructions, compaction/controls/jobs,
platforms, data migration and measured performance. No whole registry domain or
original M0–M8 stage gains blanket qualification from this partial corpus.
