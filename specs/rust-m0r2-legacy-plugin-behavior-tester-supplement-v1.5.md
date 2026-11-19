# Public acceptance supplement v1.5 — 1-078 / M0.54.r02

- **HD01**. One actual owned test from the historical-lock legacy profile. Actual file plugins load in order A,B.
- **HD02**. Fixed context IDs ses_hd, msg_hd and prt_hd. Match exact each public fixture input and output, including the unchanged fields.
- **HD03**. Eight public hook outcomes. chat.message and command.execute.before receive associated parts A then B. tool.execute.before args.order and tool.execute.after output become AB. experimental.chat.messages.transform yields messages A and B. experimental.session.compacting yields context A,B. experimental.text.complete text and tool.definition description become AB.
- **HD04**. Each trace is A:start, A:end, B:start, B:end, exactly two executed callbacks, each input matches. B sees A's completed mutation. Sixteen callback executions total.
- **HD05**. One selected exact passing scope, natural exit, owned root removed and exact pinned fixture receipts, canonical and independent audit.
- **HD06**. This runs dispatched hook callbacks. No actual command, tool, model or compaction integration claimed. No full legacy or Epic acceptance.
