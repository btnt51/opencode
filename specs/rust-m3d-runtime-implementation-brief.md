# M3D runtime correction — implementation brief v1.1

Existing M3D02/03/04/07/08, paired v1.5/publicschedulev1.3 unchanged. Supersedes
v1.0 no-production-correction conclusion. Source correction authorized ONLY
rust/cli/src/agent/logical.rs; no fixtures/tests/dependencies/protocol/M0 edits.

Confirmed: native settle inserts linked TOOL_FAILED history for recognized
incomplete args without JS. commit emits tool.completed for every buffered tool
history message, including that unexecuted result. Distinguish actually executed
tool completions from synthetic failure results when emitting events. Never
classify by result content alone: real tool output may equal TOOL_FAILED. Preserve
valid echo completion, no duplicate events across recovery commits, linked rows,
annotations, classifications, continuation, counters and transaction boundaries.

Independent testcase fixes: stale literal[1,1,1] mustbe[1,1]; JsonlAgent._wait
returns matched event without putting it into unmatched backlog agent.events,
so terminal assertions use returned matching frame. Backlog is not raw transcript.
Tester owns only rust/e2e/test_m3d_recovery.py; never edit/read tests asimplementer.

Acceptance: completed malformed and interrupted EOF retain linkedTOOL_FAILED but
no tool.completed for call-incomplete; genuinely executed valid calls retain
completion events. 503/partialEOF/success exactly2schedules; physicalfixture
unchanged. Run affected4, fullcurrentrecoverycorpus, requiredRustchecks/affected
review. Coordinator owns briefs. No requirement changes or unresolved choices.
