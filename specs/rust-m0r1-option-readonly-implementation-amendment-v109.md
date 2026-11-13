# M0.29.b implementation amendment v1.0.9 / semantic helper v1.0.1

Scope105planned/96executions/9reuses/23records/76variants unchanged. No application rerun, production change, frozen-artifact rewrite or operation-v4. Existing helper API/ownership unchanged: `check_public_semantics(bundle: dict) -> list[str]`, decoded public inputs, no I/O/other-source inspection. Text/calendar checks remain mandatory.

## Exact public policy-negative diagnostics

False readiness/target/parameter credit, or success relabel of the first retained failed health operation:

```text
MO#models-r1#0#op-1:OPTB05.LIFECYCLE
```

Transfer its special retained-failure policy to the other-attempt health operation:

```text
MO#models-r2#0#op-1:OPTB05.AUDIT
```

Preserve exact IDs and validate their public supplement bindings. The115-ID exception is not a general404/transport allowance.

The SAME helper serves positive and semantic negatives; it need not be first overall. Reuse-scope precedes execute-only lookup. Preservation/phase/provenance negatives must reach their intended guards without unrelated schema/hash failure. These are observable diagnostic requirements, not a prescribed test implementation.

## Independent stats calendar render contract — semantic helper v1.0.1

This corpus uses UTC, output width80, NO_COLOR=1. Inputs are independently selected `[from_ms,to_ms)` and daily step counts. Convert to UTC day ordinals:

```text
from = ordinal(from_ms)
to = ordinal(to_ms - 1)
firstMonday = from - ((UTCweekday(from)+6) mod7)
totalWeeks = 0 if to_ms<=from_ms else floor((to-firstMonday)/7)+1
count = min(totalWeeks,53,max(1,floor(width-4)))
start = firstMonday+max(0,totalWeeks-count)*7
```

UTCweekday uses Sunday0…Saturday6. Columns are weeks, rows Monday…Sunday. A cell date is `start+7*column+weekdayIndex` (Monday index0). Outside selected date interval: space. In range/no steps: `·`. Sort distinct positive daily counts ascending; zero-based rank i among n counts has level `max(1,ceil((i+1)*4/n))`. Levels0…4 render `·░▒▓█`.

Month labels are English abbreviations. For each column choose Thursday clamped inside selected interval. Emit first month and changed months. Label span ends at next changed-month column; right-pad to span. Omit nonfinal label when longer than span; retain final label. Concatenate, trim trailing spaces, prefix three spaces.

Header is `activity`, or `activity · last N weeks` when earlier weeks are clipped (N=count). Then month line, weekday rows `Mo CELLS` … `Su CELLS`, one blank line between weekday rows and before legend `   less ·░▒▓█ more`. Prefix each weekday with its exact two-letter label plus one space. Validate actual month/cell alignment, partial-week spaces and metrics from independent range/activity. Mismatch: OPTB04.STATS_ARITHMETIC.

Models/tools/cost/full detail modes suppress calendar/default summary. A range with no usage prints `no activity in this range`, not a fabricated calendar. Surrounding header/footer/newlines retain frozen text-format oracle. Normative constants may be encoded directly in pure helper; no new artifact is required.

## Auth default text

One row per connection, integration/connection order preserved:

```text
integration.name.padEnd(maxIntegrationNameLength+2) + source.padEnd(28) + kind
```

Credential: source=label, kind=stored. Environment connection: source=name, kind=environment. Rows join LF plus one final LF. Empty: `No authenticated integrations\n` (LF). Default text does not print credential IDs/methods; JSON keeps full id/name/connections and verifies them there. Mismatch: OPTB04.AUTH_RESULT.

## Session table

Each row is id+TAB+normalizedTitle+TAB+formattedUpdated+LF. Missing/null title becomes `Untitled session`; replace every CR/LF/TAB in title with space. formattedUpdated is declared UTC/en-US `Date(updated).toLocaleString()` including time. JSON retains full declared projection. Check actual values/order/limits; mismatch OPTB04.SESSION_RESULT or applicable OPTB03 limit/alias/cardinality guard.

No required range/value may be invented. Missing public input yields safe failure plus precise question to Root; never skip a requirement. Writers remain AST/static-only, Root executes, final review required.
