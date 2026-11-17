# Public tester supplement v4 — LOCAL01–06

The v3 allocation table stays unchanged: never-created=false/false,created-deleted=
true/true,created-retained=true/false for allocated/removed. These results must come
from actual normal launcher finalization; preserve existing unallocated assertion.

For retained-root outcome,create a real temporary root/file and pass an already-
expired absolute cleanup deadline. Require cleanup failure,allocated:true,removed:false,
root/file present and no deletion process launched after deadline. Then clean fixture
under a fresh bounded budget. No permission-based failure or filesystem/SDK mocks.

Preserve prior-error handling,unconditional eligible cleanup,setup-failure zero-target
behavior and immutable evidence. Four/17 and typed inputs unchanged. Affected regressions
and current readiness precede isolated operation; first unexpected failure STOP.
Next reserved attempt4 uses --attempt4 and fresh immutable evidence namespaces.
