# M0.29.b public semantic tester brief v1.0.0

Own only `rust/e2e/tests/cli-option-readonly/readonly_semantics.py` in continuation worktree. Do not read/import main checker, other tests, production/operator/helper sources or private artifacts. Public JSON inputs and this API suffice; route missing public rules to Root.

Export `check_public_semantics(bundle: dict) -> list[str]`. No file/network/process operations. Stdlib imports allowed. Main loads verified decoded report,plan,literal_slices,literal_fixtures,oracles,owners,supplement. owners maps MO/RE/SL/AU/ST to owner reports. Return deterministic exact SUBJECT_ID:GUARD_ID strings, such as `SL-N-maxCount-repeat:OPTB03.CARDINALITY`, `ST-LIMIT-DEFAULT-PROBE:OPTB04.DEFAULT_LIMIT`. Preserve complete IDs inclcolons. Never return operands/raw streams/configuration/credentials/object dumps/private descriptors.

Guards: OPTB03.VALUE,DOMAIN,CARDINALITY,ALIAS,FORMAT and OPTB04.STATS_ARITHMETIC,DEFAULT_LIMIT,SESSION_RESULT,AUTH_RESULT,PRESERVATION.

Inspect actual values:
- Models: exact sorted catalog lines/LF; empty private result only its characterized case.
- Reload: exact successful `Configuration reloaded\n`; that line alone does not prove endpoint selection.
- Sessions: JSON fields/IDs/title/timestamps/project/directory/order match independent canonical data. Table values and declared title/time formatting match corresponding data. Numeric/alias/repeat cases validate effective row count/selection.
- Auth: full JSON projection or default text matches expected accounts/connections/IDs/order/labels/methods/environment entries. Original empty reuse retains original scope; never invent nonempty data.
- Stats: independently derive actual totals/token-cache components/cost/project/range/model/tool rows/reliability/durations/activity/activeDays/streak/text summaries. Booleans true/false/negation/default control actual sections/format/range. Validate seeded calendar using independent public calendar/render rules.
- Limits: explicit/repeated1 gives1row per relevant detail section. Probe omittedlimit gives exactly5model+5tool rows with omissions2/1, rejects6renderedrows even if metadata says5.
- Edges: days0/1today; year repeated-first1970; empty project zero usage. Invalid numerics/choices/missing values/range conflicts follow individual outcomes.

Independent expected values come from literal fixtures and canonical baselines, not output under test. Preserve base6/probe9. If required formatting/calendar/value rules are missing, ask Root and return safe missing-input failure; never guess/skip. Main owns negatives and calls same helper. Plan first; only AST/static checks, Root runs tests. Return stable file SHA and stop editing after handoff. Requirements remain M0.29.b v1.0.8 scope105/96/9/23/76.
