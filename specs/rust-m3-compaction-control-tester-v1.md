# 4-065 / M3.17.r02 — public tester brief v1.0

Return a test plan before edits. Own `rust/e2e/tests/m3-compaction-control/` in `rust/target/continuation-worktree`. Read only the public fixtures from `m3-prepared-compaction`, `m3-native-window` and `m3-control-admission`. No production-source or database inspection.

Use real logical `serve` with explicit `openai-responses`, instructions v2 and TUI compatibility. Use isolated profiles and a controlled local Responses provider. Bearer POST `/experimental/m2/command` accepts `{id,op,...}` and returns `{id,ok,result}`. Standard operations include `session.create`, `session.prompt`, `session.compact`, `session.awaitIdle`, `session.history`, `session.resume`, `session.interrupt` and `close`. Read `messages` from `session.history`.

Use Basic `opencode:<token>` for HTTP. POST `/api/session/{sid}/compact` with `{id,delivery?}` returns 200 `{data:receipt}`. GET `/api/session/{sid}/inbox` returns `{data:[receipts]}`. PATCH `/api/session/{sid}/inbox/{id}` with `{delivery:"queue"|"steer"}` returns 204 while pending. DELETE the same inbox path returns 204 for pending or unavailable IDs. Log GET `/api/experimental/session/{sid}/log?follow=false` returns SSE JSON.

Create Sessions used by `/api/session/{sid}/…` through the public compatibility POST `/api/session` with `{id,location:{directory}}` and verify the 200 receipt. Use the resulting ID for native commands against the same Session. Await idle after releasing any deliberately held response.

A finished success is `session.compaction.ended`. Correlate it with the preceding `session.compaction.started` carrying the admitted `inputID` in durable sequence. Failure is `session.compaction.failed` with the admitted `inputID`. Keep an ordinary provider response held while testing pending cancellation or edits so the control remains pending until the client action.

- CC-R01. Hold an ordinary provider response. Admit queued compaction, retry its ID, then simultaneously submit new IDs. Receipts match the single existing pending control with its ID, creation time and delivery. Assert 409 for cross-Session and occupied-user ID conflicts and 404 for an unknown Session.
- CC-R02. Change pending delivery, cancel and repeat DELETE. Expect empty inbox, one cancellation fact, zero compaction provider calls and no projected compaction. The cancelled ID can be admitted again. Reusing an already delivered ID returns 409, including after failure.
- CC-R03. Execute real compaction after ordinary conversation. Assert one start and one terminal result, no pending receipt and completed history. Advisory resume and reopen do not execute it again. Provider 503 or fresh-Session unavailable yields failed history and a single failed log with matching `inputID`, error and the prior history/checkpoint intact.
- CC-R04. Hold real compaction after delivery. DELETE returns 204 while it remains active. Interrupt, release the fixture and await settlement. Assert one failed compaction with `error.type:"aborted"`, nonempty message, no success for that operation, no pending control and prior checkpoint intact. A new control after ordinary conversation can succeed.
- CC-R05. Reopen the same profile after cancellation and terminal results. Confirm they persist without extra execution and that a second Session remains independent.

Use public provider observations, history and log. Distinguish newly generated fixture answers from earlier checkpoint-covered answers. Startup ≤30s, command ≤15s and cleanup ≤10s. Release provider holds before shutdown. Coordinator runs `python3 -m unittest discover -s e2e/tests/m3-compaction-control -p 'test_*.py' -v` from nested `rust/`.
