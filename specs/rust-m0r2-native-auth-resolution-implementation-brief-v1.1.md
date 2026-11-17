# DIRECT first resolution — implementation brief v1.1

Task/budget: `M0.32.r02.direct-auth-resolution`, attempt 1/14.
Author: analyst `original_plan_contract`; coordinator records its paired brief and
public appendix before a writer starts. Baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **DR01 — scope.** Qualify first native auth result/absence per distinct declared
  mechanism, not 43 literal executions. Reuse the accepted 43 namespace /38 ID
  /76 path applicability. Distinguish literal N from source-based composition K.
- **DR02 — LLM.** Use genuine `model.route.auth.apply(AuthInput)` through the
  named public provider namespaces. The paired public appendix fixes 49 cases:
  option/Redacted/Config fallback, ordered/empty env, custom/none, no-env compatible
  facades, Gateway nullish choice, Azure authorization removal, Anthropic Settings,
  explicit Bedrock/Mantle bearer and Vertex express/accessToken branches.
- **DR03 — opaque facades.** Qualify 29 media/evaluation cases using genuine
  `RequestExecutor.fetchLayer` and an owned loopback HTTP receiver returning 401.
  Valid auth produces exactly one request and typed Authentication; absent auth
  produces zero requests and typed auth-resolution InvalidRequest. No fabricated
  executor, model response, inference, external network or user credentials.
- **DR04 — time/bindings.** Auth itself is not memoized. Each case gets a fresh
  native selector and genuine ConfigProvider; `fromEnv` snapshots on construction.
  Observe Alibaba lazy first load separately from eager Bedrock/Vertex selection.
  No default ADC/IAM: those remain separate residual owners.
- **DR05 — isolation/cleanup.** Clean child env before imports; owned XDG/TMPDIR
  and OPENCODE_TEST_HOME, never assign HOME/CODEX_HOME. Private loopback-only network
  namespace, Python AST and own TS parse before execution. One target ≤180s,
  parent ≤210s, scope release ≤10s. Raw logs go directly to owned files. Bounded
  waits, owned PGID/reap/finally cleanup, actual listener refusal before child exit.
- **DR06 — acceptance.** Freeze the appendix oracle before execution. Persist
  each public case outcome before assertions; first mismatch ends the attempt.
  Expected typed failures are outcomes, not failed gates. Require public tester
  verdict and independent reviewer CLEAR. Explicitly retain ADC/IAM/LOCAL/EXTERNAL
  and whole-r02/M0.32 limits.

Production write paths: **none**. Tester alone owns
`rust/e2e/tests/native-auth-resolution/`, including its launcher. Coordinator owns
`specs/rust-m0r2-native-auth-resolution-*`, the matching evidence directory and
the existing shared task-counter entry. Do not edit accepted evidence or unrelated
work. Tester receives only the paired public brief/appendix and minimal operations.

Private composition: the 27 shared bearer facades reuse representative native N
with their accepted auth forwarding K. Replicate/Runway reuse bearer CA/ST and
queued FA composition, not literal execution. Header/raw/Token/Key, custom/none,
fallback, eager and wrapped error paths remain distinct. Accepted profile facet
map: `specs/evidence/rust-m0r2-config-profile-reconciliation/profiles3.json`.
The source/reuse decision is recorded separately; no source declaration is N.
