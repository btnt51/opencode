# Public tester supplement v3 — LOCAL01–06

Four/17 oracle unchanged. Unallocated root reports removed:false even when its
proposed path does not exist. Absence alone is not deletion evidence.

| History/result | allocated | removed |
| --- | --- | --- |
| Never created | false | false |
| Created and deleted | true | true |
| Created and remains present | true | false |

Retain the unallocated-root regression requiring removed:false; use same actual
finalizer as launcher. Allocated-root cleanup remains unconditional,bounded and
independently supervised despite previous cleanup errors. Preserve primary failure
separately. Setup failures start zero targets,evidence outside roots.

Exact unchanged typed inputs may reuse strict2. Current cleanup regressions and
readiness must pass before isolated operation. First unexpected failure STOP.
Next reserved attempt3; evidence/CLI use --attempt3 without overwriting old artifacts.
