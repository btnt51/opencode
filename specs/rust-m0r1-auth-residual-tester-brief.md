**PUBLIC TESTER BRIEF — M0.24 v1.0.3**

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
