# M0.20 public tester brief v1.0.6

STATS01–06, one ordered unittest, TEN exact CLI calls. PUBLIC data/number fixture:
/home/btnt51/ai/opencode/rust/target/continuation-worktree/specs/rust-m0r1-stats-public-fixture.json
PUBLIC formatting/field companion:
/home/btnt51/ai/opencode/rust/target/continuation-worktree/specs/rust-m0r1-stats-public-oracles.json
Both normative; runtime env ROOT_STATS_FIXTURE_PATH/ROOT_STATS_ORACLES_PATH supplies these files. Numbers remain independently fixture-grounded, never another API's aggregate response. Final writing GO follows coordinator routing. No inference/external endpoints/private source/storage inspection.

Public companions:
- /home/btnt51/ai/opencode/rust/target/continuation-worktree/specs/rust-m0r1-source-runtime.md
- /home/btnt51/ai/opencode/rust/target/continuation-worktree/specs/rust-m0r1-session-delete-tester-brief.md v1.0.2, helper operations only.

Exact setup:
```python
import test_mcp_list
inner = test_mcp_list.TestMcpList("test_three_profiles")
# Immediately register independent outer cleanup checking inner.doCleanups().
inner.setUp()
inner.profile_roots = {"empty": inner.root / "project"}
inner.bootstrap = inner.profile_roots["empty"]
inner._configure_environment()
inner._install_runtime()
```
No precreation/bootstrap config overwrite. Read ROOT inputs from parent os.environ. Retain actual original config bytes. Preserve inherited namespaces/profiles.empty.cwd; add stats; persist ROOT_TUI_ARTIFACT_DIR/stats-public-evidence.json, originals PRIVATE/hash-bound.

Order: setup/preflights/owned Git projects→configure/start/HTTP health/public distinct locationIDs→EMPTY BEFORE any template/import→two genuine templates/six imports/full field readback→remaining nineCLI→cleanup. Git identities/commits local/unsigned/nohooks per fixture, no global changes. GET/api/location?location[directory]=ABS_PATH returns unwrapped directory/project.id. Public session create/export/import shapes and unique literal IDs in fixture; assert seed IDs absent, preserve each submitted message/tool/usage/model/time field by message ID, allow extra normalized metadata. Retain canonical exports separately.

All calls cwdA/bootstrap, explicit auth extra_env={"OPENCODE_PASSWORD":"mcp-list-test-password"}. HTTP Basic opencode:mcp-list-test-password. Refused owned bound non-listening socket held throughout. Nine successes natural0/empty stderr; refused natural1/empty stdout/exact Could not reach server at REFUSED_URL+LF (no Error: prefix/extras).

Use exact text templates for EMPTY,MODELS,TOOLS,COST,FULL_LIMIT, substituting execution Y only in EMPTY. CURRENT/TODAY/YEAR_PROJECT/ALL_PROJECT: unwrapped StatsInfo, two-space pretty JSON plus final LF. Validate complete fields against fixture/oracle: ranges, counts, five token components, cost, model identity/steps/tokens/cost, tools/medians, activity, activeDays/streak. Compare tied tool rows by name, descending call counts; retain actualorder. Anchor/date/range substitutions in companion; dynamic to-1 inside actual command before/after wallclock. Fail if UTC execution day changes. No seeded default heatmap/calendar TEXT or standalone acceptance; these remain M0.29/fullM6.12 unproven.

Public service port held through setters/released before start; service_maybe_started beforehand. Setters0/empty streams; start/status0/exact U+LF/empty stderr. Source status full suppliedargv0/stopped+LF; P --version0/opencode vlocal+LF, empty stderr.

GET U/api/info health initially/aftercases: flat versionlocal, positiveintegerpid, string-arrayurls includesU, paths.tmpstring; extrasallowed. Readiness90s/request10s-or-remaining, retryonlyvalidtyped503; unexpected/malformed/transport/readfailure retained/fails. Stats HTTP GET /api/experimental/session/stats accepts numeric from/to, optional project, timezone=UTC, tools=none|summary|detail; response {data:StatsInfo}, CLI JSON unwrapped. Preservation GET /api/session?parentID=null&order=desc&limit=20 →200 {data:[SessionInfo,...],cursor?:...}; GET /api/session/active →200 {data:{}}. Template-create POST/api/session and export GET/api/experimental/session/ID/export both return200 with data envelopes; imported export readback uses the same route. After each of nine seeded calls require identical canonical exports, unchanged config/inventory IDs, active {data:{}}, stablehealth; pagination metadata permitted.

Save every operation before next/assert; JSON-safe exact full/partial bytes/status/errors/timing. Every preflight/Git/service/CLI process validates start/reap/expected exit/bounds/no harness timeout/signal/fallback. CLI30s/HTTP10s/service90s/frozenstoppedwitness10s. Every existing TimeoutExpired stage retains available stdout/stderr snapshots before furtherwait/signal/raise, preserving earlier snapshots/finalfacts; fallback waits2s. Independent cleanup continues after earlier errors, actual frozen result persisted.

Owner ONLY rust/e2e/tests/cli-stats/test_stats.py, fresh plan first/AST only. Root runs focused unittest/OS/checks/publication/review. No new cases/framework.

## Public health clarification v1.0.3

Authenticated GET U/api/info uses the SAME complete FLAT schema for BOTH200 and retryable503: {version:"local",pid:positive integer,urls:string-array includingU,paths:{tmp:string},...}. NO data wrapper; extras allowed. One shared90s readiness deadline, each request≤10s/remaining. Firstvalid200 establishes ready; retryONLYcomplete correctlytyped503. Malformed/read/transport/unexpected status is retained and fails. No case/numeric/format changes.

## Existing operation repairs v1.0.4

Reuse already installed inner.bootstrap runtime for EVERY call; no duplicate runtimecopy/symlink/genericrunner. Preserve actual inner.bootstrap/opencode.json bytes. Extend inherited inner.evidence with stats; keep service/profiles/runtime namespaces and actuallywrite required stats-public-evidence.json. Persist actual frozen cleanup outcome. Record operationkind and casename distinctly without recorder argument collisions. Setters empty stdout; START and status U+LF. OLD is exactly J-1ms, not Dec31midnight. Resolve whole placeholder values or longest names first: $D must not corrupt $D_MINUS_1. Compare tiedrows on copies; retain untouched actual JSON/order for prettyserialization and evidence. Preserve HTTP status/timing/errors/fullpartialbytes including IncompleteRead.partial before failure; readerrors fail even200. Use documented inner._run forGit/preflight/CLI; validate allstart/reap/exit/signal/timeout/fallback/elapsedfacts. Register reservedsocket cleanup immediately; independently continue boundedcleanup after earliererrors. No new cases/framework/oracles. R1 remains setupERROR0.014s BEFORE ANY CLI, not application result.

## Public import metadata clarification v1.0.5

Public import mayrefresh info.time.updated. INPUT clone changes only ID/title, no timestamp alignment. READBACK preserves expected ID/title/destinationproject, time.created and all other supplied info fields EXCEPT time.updated. EVERY submitted message/tool/model/token/cost/time field stays exact. Retain actual refreshed updated and complete canonical export as baseline; ALL subsequent stats checkpoints require whole export equality. No numeric/case/format/cleanup changes.

## Rechecked runtime cwd/evidence contract v1.0.6

inner.root is disposableparent, NOT installedruntimecwd. EVERY preflight/version/Git/stats _run uses cwd=inner.bootstrap. Target otherownedGitrepo with git -C ABS_PATH while keepingprocesscwdbootstrap. Do NOT change argv/addpreload/copyanotheruntime/installpackages. Declared stats-public-evidence.json MUSTcontain the WHOLE inheritedevidence object PLUSstats, with root-level profiles.empty.cwd/service/runtime preserved, notstats-subdictalone. Before next runtime, staticallyaudit ALL processcwd arguments and whole-objectartifactserialization; returnfinalSHA afterwards. No cases/numbers/oracles changed. Preserve R1setupERROR and R2preflightFAIL; neither exercisedstatsbehavior.

## HTTP status retention v1.0.7

Record HTTP status as soon as headers are available, before attempting any body read. A later read failure must retain the known status, all available partial bytes, error and timing. Save these facts before raising or asserting; a read failure still fails the operation. All ten cases, numeric/output expectations and cleanup requirements remain unchanged.
