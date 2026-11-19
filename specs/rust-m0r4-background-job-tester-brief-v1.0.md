# Public Job lifecycle receipt v1.0

Story 1-141/M0.48.r04. Read-only approved receipt/bindings, no test/app launch. Test source and raw log opaque.

- **JB01** Public running and terminal state through Job Info, wait and background marker. No percent progress or required Job event stream.
- **JB02** JB-LIFECYCLE `tracks process-local work through explicit observation`. Selected assertions require start running/test/durable false, wait timeout 0 sees true/running; controlled release then false/completed/output done.
- **JB03** JB-BACKGROUND `retains background ownership and terminal output until notification acknowledgment`. State absent initially. Background running marker matching generated msg_ notification ID, same recovery/job identity; terminal completed/done retained until acknowledgement, then removed.
- **JB04** Actual app-service state lifecycle using in-process controlled work. No external model, shell/subagent, or actual notification claim.
- **JB05** Exact one `bun test --timeout 30000 --test-name-pattern FILTER test/job.test.ts` batch in pinned Core, regex exact two titles joined |. 2 selected pass, 0 fail, no timeout/signal, natural exit0/reap, owned loopback and root removal.
- **JB06** Stable input/argv/cwd/log identities, canonical35/35, independent review. No reuse scope beyond these selected assertions or broader restart/cancel/parity.
