# Public clarification v5a — lifecycle clocks

Four/17 unchanged. Existing live marker file:
<OPENCODE_TEST_ROOT>/<scenario>/lifecycle.jsonl,where scenario is the child CLI
argument LOCAL_SUCCESS/LOCAL_EMPTY/LOCAL_HTTP_FAILURE/LOCAL_DECODE_SHOW_FAILURE.
No separate marker-path environment variables.

```json
{"event":"before-app-disposal","at":"<UTC ISO-8601 timestamp ending Z>","pid":123}
{"event":"after-app-disposal","at":"<UTC ISO-8601 timestamp ending Z>","pid":123}
```

No serialized caseID field. Correlate by assigned scenario directory/CLI argument
and require both marker PIDs match the launcher's child PID. Preserve this format.
Parse UTC wall-clock at into epoch milliseconds; require exactly one valid pair,
matching PID,start≤end≤start+10000ms. It is not a monotonic timestamp.

At start observation,sample parent wall/monotonic clocks together:
remaining=max(0,(startEpochMs+10000-observedWallEpochMs)/1000)
scopeDeadline=observedMonotonic+remaining.
Earlier child/overall deadline wins; do not grant an extra10s after observation.
Require complete valid markers after child exit; copy file outside root before
removal to <runtime-evidence>/<scenario>.evidence/lifecycle.jsonl. No runner/type
or marker-format changes are needed by this clarification.
