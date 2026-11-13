**PUBLIC TESTER BRIEF — M0.24 v1.0.4**

Requirements AUTHR01–06 and the complete17-observation annex are mandatory. Author one runnable stdlib unittest; plan first; execute AST/static checks only. Own only C’s `rust/e2e/tests/cli-auth-residual/test_auth_residual.py`. Exactly one test must be discovered.

Import helper module only:

```python
import test_mcp_list
inner = test_mcp_list.TestMcpList("test_three_profiles")
```

Do not import its TestCase class directly or inherit from it. Register independent cleanup before `inner.setUp()`. Then assign:

```python
inner.profile_roots = {"empty": inner.root / "project"}
inner.bootstrap = inner.profile_roots["empty"]
inner._configure_environment()
inner._install_runtime()
```

Do not pre-create bootstrap. Read ROOT inputs from parent environment. Approved operation references are the source-runtime companion and session-delete tester brief v1.0.2; do not inspect helper/production implementations.

Use `_run(complete_argv,cwd=inner.bootstrap,timeout=…,extra_env=CASE_ENV)`. Case service calls use selected prefix/binary plus `service …` through `_run`, with that case’s environment—not default helper service namespace. Preserve actual documented result fields and partial/fallback facts.

The clean base client environment must omit both `OPENCODE_PASSWORD` and `OPENCODE_SERVER_PASSWORD`. Derive each launch environment independently; add only that observation’s declared values. “Absent” means remove the variable, not empty text, an alias or `None` subprocess value.

Before service startup, install selected configuration/plugin files and configured server token exactly as the annex states. Use independent owned service/state per observation. All requests use the exact encoded `location[directory]` query; require returned location equality.

Verify/copy opaque fixture bytes by manifest; do not inspect/rewrite plugin code. Use genuine selected artifacts; no runtime channel override. No real accounts, keys, provider calls or user services.

Unconditionally assert frozen exact oracles. JSON is exact two-space formatting plus LF, with independently expected U→G contents. Login uses80×24 PTY, prompt-triggered CR and approved logical predicates; retain every raw byte/input boundary privately and drain trailing output, treating post-completion EIO as EOF.

Save the whole inherited evidence object plus `auth_residual` at `ROOT_TUI_ARTIFACT_DIR/auth-residual-public-evidence.json`. Persist results before assertions/next actions and in finally paths. Keep original diagnostic streams private/hash-bound; assertion failures must not print them.

CLI≤30s; start≤150s; stop≤90s; each complete HTTP operation≤10s; post-stop shutdown observation≤10s. Require actual start/reap, expected exit, no timeout/signal/fallback. Shared runner need not contain `fallback_used`; reject actual fallback attempts/exhaustion. Independently attempt every cleanup stage and save actual outcomes.

Root alone executes capability/full runtime, checks and review. R1/R2 remain unaccepted.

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
