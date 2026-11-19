# Public Move control receipt audit v1.0

Story 1-140/M0.48.r01. Read-only. Verify only approved projection and binding records; raw artifacts opaque. No test/app execution.

- **MC01** Move accepts Session/destination/optional delivery and returns void in Core, HTTP204 in source contract. Generated ID, repeat can enqueue another control. Reject unavailable destination via Session.DestinationUnavailableError with exact directory. No separate HTTP409 contract, pending exclusivity or supplied caller ID.
- **MC02** M0F06 selected real sequence op20 void, op76 enqueued steer seq13, op78 delivered seq15 with same inboxID, op79 moved seq16, op92 final location matching requested directory. Preserve same Session.
- **MC03** MC-PENDING asserts source still active while pending, repeated queued control, eventual recovery after source disappears, other synthetic input preserved and new control for current destination.
- **MC04** MC-REJECT asserts exact unavailable destination error with unchanged placement and empty inbox.
- **MC05** Bound Core CWD, Bun1.4.2 and pinned source exact. Two selected test names `applies a move immediately when the source directory no longer exists` and `rejects an unavailable destination before admitting the move`. One batch `bun test --timeout 30000 --test-name-pattern FILTER test/session-move.test.ts`, filter joins both names by |. 2 pass, 0 fail, no timeout, exit0/reap and owned root removed.
- **MC06** Accepted archive/hash, accurate focused receipt/cleanup, canonical35/35. Differentiate source contract from selected runtime cases. No model/provider, general platform, cancellation/restart or broader claim.
