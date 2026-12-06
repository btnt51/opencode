# 4-068 / M3.17.r03 — public tester brief v1.0

Use the exact isolated two-Location `m3-control-order` public fixture in the 4-051 tester brief. Own that dedicated test directory. Return a plan before edits. Mark OR-D01–04 separately from CPY-R01–03. No production/source, database or agent-context inspection.

- OR-D01. Hold an ordinary provider response. Admit Q1/Q2 queued and S1/S2 steered. While held, both queued items remain pending. Release. Observe S1 then S2 at the next eligible boundary and no queued markers in that request.
- OR-D02. Stage Q1/Q2 with `resume:false`, then initiate draining. Hold Q1’s actual request. Verify Q1 delivered and Q2 pending, and Q2 absent from Q1’s request. Admit steer S while Q1 is held and release. S comes before Q2. Both eventually deliver once.
- OR-D03. After real prior conversation, hold an ordinary request and admit queued compaction C, steered S and later queued Q. Release. Observe S before successful C, then Q after C. Also check provider failure and pending cancellation of C release ordinary work without discarding it. Cancelled C produces no compaction call.
- OR-D04. Acknowledge changing an item between queue/steer or cancelling it before releasing a held request. Observe final delivery order, absence of cancelled input from provider requests and durable settlement after same-profile reopen. A settled compaction never runs again on reopen.

Use actual Responses `compaction_trigger` observations independently of ordinary provider calls. If explicit resume is used to initiate staged idle work, it can also start ordinary continuation. It does not show re-execution of a settled compaction. One owned profile per case, and reuse it only for reopen. Keep startup ≤30s, command ≤15s and cleanup ≤10s. Release provider holds before shutdown. Coordinator runs the test suite.
