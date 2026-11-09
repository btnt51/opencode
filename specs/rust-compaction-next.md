# Next Instructions integration: native compaction

Planning status, 2026-11-09. No implementation or acceptance is claimed.
Original M3 and NI07 remain mandatory; this proposal does not close them.

The next coherent deliverable should combine manual compaction admission,
real provider compaction, durable checkpoint installation and Instructions epoch
advancement. An isolated epoch reset or hardcoded summary would not establish
native compaction parity.

The accepted M0F04 reference establishes: public compact admission is durable,
steer by default and executed at a safe boundary; success installs an actual
Responses encrypted checkpoint reused by the next primary request through the
same provider/model/route; B becomes the Instructions baseline and obsolete A→B
updates leave selected request history. Failure installs no checkpoint and keeps
the prior epoch. Usage, completion/failure, provenance and reopen persistence
require public evidence. M0F05 fork remains a later integration.

Writer briefs are not settled. Three interfaces must first be specified:

- A typed native-strategy host operation using real AI compaction, returning
  replacement messages and usage. Rust owns admission, scheduling, retry,
  interruption, durable installation and epoch changes; no JS SessionRunner.
- Registration/disposal and later-registration precedence for native strategies.
  The public summary hook cannot substitute for the native strategy editor.
- An opt-in recognized Responses configuration with checkpoint-capable primary
  transport. Existing generic Chat transport cannot prove checkpoint reuse.

Likely ownership is a new Rust compaction module, narrow admission/history/driver
integration and a narrow bridge adapter/registration surface. No production edits
are authorized by this planning note. Independent tests need a separate module
and fixtures, preserving the current qualification inputs.

Interruption/cleanup, usage and checkpoint provenance belong in manual acceptance.
Automatic overflow rebuild/retry, endpoint fallback if trigger-only comes first,
fork/move/revert, broader strategy compatibility and default activation remain
explicit obligations until implemented and qualified. Next public decisions must
be recorded in paired briefs before writers start.
