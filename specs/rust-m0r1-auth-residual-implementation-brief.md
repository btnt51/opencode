**IMPLEMENTATION BRIEF — M0.24 v1.0.4**

Deliver the remaining finite auth CLI reference:17 observations—unknown-child dispatch plus the existing profile’s16 observations. Reuse accepted A01 bare-auth behavior and auth v1.5; do not replay88 cases. R1/R2 remain failed and preserved.

- **AUTHR01:** Bind unchanged accepted v1.5 evidence and frozen fixture/artifact inputs listed in the public annex.
- **AUTHR02:** Capture unknown-child dispatch separately from help. Accepted A01 plus successful list observations cover the other dispatch branches.
- **AUTHR03:** Three explicit-server client-password contrasts and login/switch/logout while the server’s environment credential is present. Use the exact variables `OPENCODE_PASSWORD` and `OPENCODE_SERVER_PASSWORD`.
- **AUTHR04:** Two declared configuration-root contrasts and eight genuine compiled channels, without a cross-product.
- **AUTHR05:** Verify independent account IDs, membership/order, U-sentinel preservation, exact streams, secret non-disclosure, actual lifecycle and independent cleanup.
- **AUTHR06:** Preserve all matrix IDs/operations/input variants. Accept five handlers and the profile only after qualification. Sixteen parameter residuals remain missing under M0.29, with original owner and accepted-use references.

No production edits or new framework. Tester owns only `rust/e2e/tests/cli-auth-residual/test_auth_residual.py`. Root owns fixture extraction, builds, capability/oracles, all runtime/HTTP/OS execution, documentation/matrix and Git.

Use unchanged A08 plugin bytes. The selected configuration/plugin files, service configuration and server environment must exist before starting each observation’s service. Every service command must use that observation’s selected source prefix or genuine compiled binary with its case environment. Default helper service commands must not accidentally target another namespace.

Root’s source/latest fixture capabilities establish compatibility, not final acceptance. Root must also complete the chosen80×24 key-login capability before final runtime GO. The full17-observation independent suite remains mandatory.

Exact JSON expectations are constructed from literal names/labels/methods and IDs bound through preceding public operations. Do not use an observed inventory wholesale as the expected CLI result. All authenticated projections contain U then G, with no extra authenticated integrations/connections.

Preserve raw private results/hash bindings; publish sanitized evidence. CLI≤30s; start≤150s; stop≤90s; complete HTTP≤10s; shutdown observation≤10s after stop. Natural expected outcomes require actual start/reap and no timeout/signal/fallback.

After all observations, run required checks and final review, then commit the finite reference. Broader provider/auth protocol coverage remains M0.32; platform execution remains M0.36; native parity and whole-command acceptance are not claimed.

Public clarification for both v1.0.3 briefs: initial authenticated `GET /api/integration` returns `{location, data:[...]}`. Locate G (`owned-auth`) and U (`owned-other`) by `id`; require each entry’s `methods` array to contain an object with `type: "key"`. A key method has no required `id`.

Additional methods are allowed. Do not inspect or execute unused command/OAuth methods. This global inventory check establishes key availability; subsequent declared integration reads remain for credential binding and verification. No additional endpoint or property requirement is introduced.

Public operation clarification for both briefs: `echo` records whether terminal echo is enabled. Disable `termios.ECHO` before launch, read back the slave’s actual flags, and record `bool(flags[3] & termios.ECHO)`.

Required `echo` remains `false`. An optional `echo_disabled` field may separately record successful disabling. Preserve the existing no-key-output, geometry, raw PTY, lifecycle and 17-observation requirements.

Public operation clarification for both briefs: persist the complete inherited evidence object plus task namespace to `auth-residual-public-evidence.json` before every assertion, next action and in `finally`. Each record may trigger one compact JSON write to that canonical path; duplicate pretty-printed snapshots are unnecessary. Preserve the helper-owned auxiliary artifact and lifecycle operations.

Retain every field, byte-safe raw/partial stream record, failure-stage snapshot and actual cleanup outcome. This affects evidence serialization only: CLI JSON expectations remain exact two-space indentation plus LF. All 17 observations and existing oracles remain unchanged.

Identical public contract addendum approved for BOTH M0.24 briefs, v1.0.4. Existing scope and oracles remain unchanged.

- **AUTHR01 — bindings:** verify the frozen fixture, accepted-evidence and genuine channel artifact bindings.
- **AUTHR02 — dispatch:** assert the frozen unknown-child streams; reuse accepted A01.
- **AUTHR03 — observations 02–07:** preserve exact credential-variable precedence, account operations and PTY predicates.
- **AUTHR04 — observations 08–17:** preserve both config-root and all eight genuine-channel observations.
- **AUTHR05 — invariants/evidence:** apply the requirements below throughout.
- **AUTHR06 — accounting:** Root reconciles matrix evidence and residual ownership without changing IDs or variants.

Read back actual slave terminal flags after disabling ECHO; record `echo = bool(flags[3] & termios.ECHO)` and require `false`.

For every HTTP operation, retain received headers/status before reading the body. Preserve available complete or partial bytes, read errors and timing on every path; incomplete responses fail acceptance.

Independently construct the full authenticated account projection: U before G, exact bound credential IDs, connection order and fields, including exactly the declared environment connection and no extras. Do not derive expected inventory from the observed response. List stderr must be empty. Enforce natural CLI completion within 30 seconds, service start within 150 seconds and stop within 90 seconds.

Evidence must remain saveable before helper setup completes. Preserve the whole inherited object plus task namespace, and independently attempt the canonical final save even if auxiliary saving or helper cleanup fails. Arm owned-service cleanup before invoking start. A single compact canonical full-object write per record is permitted.

On every PTY failure path, retain available raw output, sent input, fallback actions and actual lifecycle facts. Cleanup stages must proceed independently within their bounds despite earlier errors; retain all outcomes without masking the original failure.

Failure reports may expose case IDs, hashes, lengths and failed predicates, but must not print private raw operands, credentials or diagnostic streams. All 17 observations, exact output oracles, source/channel conditions and independent cleanup requirements remain mandatory. No mocks or new framework are introduced.

An unchanged complete canonical snapshot already saved after the latest mutation satisfies “before every assertion” for subsequent checks. Do not rewrite identical evidence per predicate.

Flush every new record or changed field before assertions or the next action, and ensure the final snapshot is persisted in `finally`. Preserve all staged partial data and cleanup outcomes; no new tracking framework is required.

Scoped AUTHR05 corrections follow [the public atomic mini-briefs](rust-m0r1-auth-residual-atomic-corrections.md), sequentially A, B, C. No scope or oracle changes.

Public clarification: if a response delivers body bytes and a later read times out without `exception.partial`, the final record must retain all bytes already received. This applies to both success-status and error-status responses.

Use a public stream API that exposes chunks, retaining each chunk before the next read. Incorporate any exception-provided partial bytes without losing or duplicating earlier data. Preserve known status, headers, timing and the read error; the incomplete response still fails.

No new scenario, fault injection or framework is required. Mini-A and all 17 observations remain unchanged.

Public stdlib operation clarification for Mini-B: use `response.read1(4096)` where supported, or an equivalent stream API that returns available chunks without waiting to fill the requested size.

Retain each returned chunk before the next read. On failure, preserve prior chunks and any `exception.partial`, merging them without duplication. Record exact received bytes, known status/headers, timing and the error; enforce the existing total deadline and reject incomplete responses.

Do not fall back to an all-or-nothing buffered read that can hide a received prefix on timeout. No new scenario, framework or scope is introduced.

Public Mini-C clarification: after a PTY exception, independently attempt a bounded drain of available terminal stdout after child stop/reap and before closing the descriptor. Preserve queued bytes plus EOF, read-error and elapsed-time facts alongside collected stderr.

Treat PTY `EIO` as EOF where applicable. Drain failure must not skip remaining cleanup or replace the original exception. Existing deadlines, 17 observations and scope remain unchanged; no new scenario or framework is required.
