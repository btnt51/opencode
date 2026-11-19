# M0.45.r03 continuation reads current durable history v1.0

Story 1-143. M0.45.r01 accepted. G01/G02 prior scopes do not cover actual between-request history changes. Use two exact unchanged pinned Core runner tests.

- **HR01** Establish history refresh after both a completed local tool and a new steer during active request. Request count alone insufficient.
- **HR02** Tool case has two controlled model requests; second has user, assistant and tool roles. Echo executes once with hello, persisted input/output and final Done. Durable event order step.started/tool.called/tool.success/step.ended.
- **HR03** Active steer case gates first request, then adds Change direction. Next request includes both user texts in order and final durable projection user/assistant/user/assistant.
- **HR04** Exact two-case filter in bound Core, 2 pass/0 fail, Bun1.4.2 and shared selected wrapper.
- **HR05** Scripted in-process provider, actual Original Core and owned loopback-only scope, pinned inputs, natural exit/reap/root removal.
- **HR06** Bound logs/canonical and independent final review. No code/test edits. Incomplete stream, continuation rejection/full context, restart and arbitrary external history mutations stay separate.
