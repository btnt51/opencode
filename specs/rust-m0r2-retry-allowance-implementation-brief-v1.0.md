# M0.45.r02 pre-output retry preserves Step allowance v1.0

Story 1-142. M0.45.r01 accepted. Existing G02 ties two wire calls to one assistant identity. Configured allowance requires exact unchanged pinned execution.

- **RA01** Bind baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and actual Bun1.4.2. Reuse accepted SO wrapper and unchanged selected Core test.
- **RA02** One scenario retries a model call without consuming the logical agent step. Sets build.steps=2.
- **RA03** In-process model initially fails before output, retries successfully with echo recovered, then final request. Three requests total. Retry remains tool-capable with no max-step warning. Final request uses toolChoice none and max-step warning while retaining definitions.
- **RA04** Execution list recovered, three persisted Step-starts, one retry event and two projected assistant records.
- **RA05** One exact pinned Core test command, per-test30s/outer180s, one passing named test RA-ALLOWANCE, zero failures. Owned loopback, live runner and scripted in-process model/clock. No actual upstream HTTP status claim.
- **RA06** Bind exact inputs/receipt/cwd/raw digests, exit/reap/temporary root proof. Canonical verification and independent evidence review. No application or test source changes.
