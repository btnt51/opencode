# TESTER BRIEF — M0.29.b clarification v1.0.17

For remaining:cli:stats:param:json#variant-0#atom-0 use designated ST-B-all-T at stats-captures-v1.json#/captures/8.

Expected facts:
- Exact target arguments stats --server U --all=true.
- Json omitted: no --json, --json=... or --no-json.
- Effective jsonfalse.
- Natural exit0.
- Text output including independently specified activity/calendar presentation.
- Existing selection, full output semantics and preservation checks apply.

Resolve via published predicate required observation and coverage evidence, with ST-B-all-T#argv, ST-B-all-T#selection, ST-B-all-T#value, ST-B-all-T#preservation. Valid sibling --all=true does not supply/enable json.

ST-C01 explicitly supplies --json: valid JSON evidence, not eligible for this omitted-json atom.

A negative substituting ST-C01 for designated observation must fail existing exact evidence-mapping guard OPTB01.VARIANT_MAP. Actual text/output corruption retains existing specific semantic guard. Do not redefine omission, accept expected label without evidence or change frozen inputs.

All105plannedrows,96executions,9reuses,23records,76variants,150contracts,57checks unchanged. No new capture required. Existing v116 fact-class correction plan and main-only ownership remain; helper API/ownership unchanged. Unit execution requires final stable handoff and explicit Root GO.
