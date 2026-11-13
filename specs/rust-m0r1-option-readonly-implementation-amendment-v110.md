# M0.29.b implementation amendment v1.0.10 / semantic helper v1.0.2

Mandatory root-problem/contract recheck after actual r6/r7: validator assumptions were narrower than declared support/null schemas; the session-timezone declaration also needed correction. Correct only tester-owned validation. Scope105/96/9/23/76 unchanged; no runtime/data rewrite or new Original execution.

Supporting server names are string|null, validated against declared owner/attempt/operation/generation records. U, V, StandaloneSeed and StandaloneReadback are legitimate declared roles. Another explicitly declared string/null needs the same exact evidence; names alone establish neither legitimacy nor target selection. Require operation association, host/namespace generation, actual launch/finish/cleanup, applicable seed-stop/readback chronology and independent nonrunning outcome. A target's U/V/private-child proof remains separate. Schema-valid unrelated-generation/operation or chronology negatives must fail their lifecycle/audit/phase guards.

Descriptor-only fixed baselines with public_base64:null retain independent length/hash/mode/provenance and both-snapshot checks. Never decode null, invent bytes or omit preservation.

## Corrected session table — semantic helper v1.0.2

The earlier v1.0.9 UTC instruction for SL tables is superseded. SL captures have TZ absent and use retained local-time configuration, corroborated as Europe/Moscow. Format canonical updated epochs with en-US display conventions in that zone; UTC+03 applies to EVERY fixture row. Include time, omit fractional seconds, preserve table separators/title normalization. For this fixed fixture a constant +03 offset is sufficient; this is not general platform/DST qualification.

```text
updated 1794560858961 -> 11/13/2026, 12:07:38 PM
```

Check all rows, not only the example. Wrong timezone fails the existing session-result/value guard; do not relax timestamp checks. ST explicitly sets TZ=UTC; stats calendar rules remain UTC.

Timezone provenance must stay honest: retained mount/environment evidence and current corroborating host zone-file observation with its limitations. A hash observed now is not a prelaunch-captured hash. Canonical epochs remain independent expected data.

## Empty lifetime project selection

ST-P-empty argv includes stats --server U --all --json --project "". No year is supplied; lifetime selection is independent of explicit year. Omitted year must not become an invalid calendar argument.

Require actual JSON zero sessions/prompts/steps/subagents/cost, zero token/cache components, zero tool totals, empty activity/models/tool usage, and:

```text
range.from == range.to
1794562910404 <= range.from <= 1794562917913
```

Bounds are the retained case's public timing evidence. Observed equality at1794562917755 is retained, while the independent semantic rule is equal empty bounds in that interval. Empty project must not become omitted/all-project selection. Use existing arithmetic/range guards for wrong values.

Existing helper API/ownership/no-I/O restrictions unchanged. Normative fixture constants may be encoded directly; no new input artifact or operation-v4 is required solely for this clarification. All previous lifecycle/selection/audit/semantic/negative guards and text/calendar checks remain mandatory. Main and helper stay stopped until their owning testers receive this amendment; Root alone runs actual checks, then affected review is required.
