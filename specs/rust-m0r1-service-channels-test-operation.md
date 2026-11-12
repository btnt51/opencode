# M0.23.b public scenario/operation annex v1.0.0

Profiles c1 latest,c2 beta,c3 next share service.json; c4 prod uses service-prod.json; c5 feature/a and c6 feature?a use service-feature-a.json. All versions9.8.9, --version exact exit0/stdout opencode v9.8.9+LF/stderr empty. Other accepted artifacts unchanged.

Per scenario Q inside owned fixture: OPENCODE_TEST_HOME=Q/home; OPENCODE_CONFIG_DIR=Q/config; XDG_STATE_HOME=Q/state; XDG_DATA_HOME=Q/data; XDG_CACHE_HOME=Q/cache; XDG_CONFIG_HOME=Q/xdg-config; TMPDIR/TMP/TEMP=Q/tmp. Create necessary directories. Configuration Q/config/FILENAME; registration Q/state/opencode/FILENAME. Other current/legacy service filenames initially absent.

Create mode0600 config JSON with indent2+LF, ordered fields hostname:"127.0.0.1", port:P, password:"service-channels-test-password", cors:["https://service-channels.example.test"], env:{"M023_CHANNEL_MARKER":MARKER}. P reserved owned nonzero port; keep reservation through setup, release immediately BEFORE first start. Marker literal channel for B01–06, "shared" for B07, "collision" for B08. Config bytes unchanged throughout. Marker is test data, never channel override. Root OS may inspect only this declared synthetic env marker.

Record separate initial stopped-status control (selected first binary) before each scenario. B01–06 in profile order, exactly seven service operations:
1 get env M023_CHANNEL_MARKER (exact MARKER+LF)
2 start
3 status
4 start (reuse)
5 restart (replacement)
6 stop
7 status (stopped+LF).

B07 one shared config, exactly LATEST start; BETA start; NEXT restart; LATEST stop; LATEST status. First2 same U+generation, restart new generation at U, stop ends it. service.json; prod/feature/local registration files absent.
B08 one collision config, exactly FEATURE_SLASH start; FEATURE_QUESTION start; FEATURE_QUESTION restart; FEATURE_QUESTION stop; FEATURE_SLASH status. Same sharing/replacement/stop rules; both select service-feature-a.json, no separate question namespace.

Success start/restart/repeat/status stdout U+LF, stop stdout empty, final status stopped+LF, getter as above; success exit0/stderr empty (initial Root capture must freeze exact facts before final GO). U=http://127.0.0.1:P, consistent normalized trailing-slash treatment declared in final oracle. Each successful start/repeat/restart followed by authenticated GET U/api/info, Basic opencode:service-channels-test-password. Require 200 flat object version9.8.9, positive integer pid, urls:string[] containing U, paths.tmp:string; extra fields permitted. Typed503 of same complete shape may retry within one15s ready deadline; each request<=5s/remaining. No data wrapper. Unexpectedstatus/transport/read/malformed fails retained.

Retain actual registration {id,version,url,pid,password}; raw credential-bearing config/registration private/hash-bound. Health PID/version/URL match registration. Reuse identity and generation same; restart replaced. Root corroborates genuine selected compiled profile. After stop independently listener unreachable and old generation nonrunning<=10s; don't infer shutdown from absentregistration/CLIexit. Tester probes listener, Root OS audits process generations.

Start/restart150s (unchanged120s product timeout), stop90s, otherCLI30s. Save all actual timeout/fallback facts; none qualify natural success. Each scenario public selected stop cleanup registered BEFORE start, even if initial actions fail; independently continue cleanup/listener check/helpercleanup/finalsave. Configbytes/unrelatedsentinels/all six artifact hashes/modes unchanged. DB node presence/kind only, NEVERbytes. Root does not forward private captures to tester. Initial capture then exact public oracle amendment, final independent unittest and review. Finite8 scenarios only; childc legacy/host failures remain separate.


## Analyst amendment v1.0.1 — registration and shared scenario roots

The owned Q/state/opencode/FILENAME is a documented public discovery JSON interface. Tests may parse and retain id/version/url/pid/password, never DB contents. General discovery schema permits optional id/version/password, but controlled genuine-service scenarios REQUIRE nonempty string id, version9.8.9, matching U, positive integer pid matching health, and configured synthetic password service-channels-test-password. Retain credential-bearing originals private/hash-bound.

B07 uses one shared Q/config/state namespace across latest/beta/next; B08 one across feature/a and feature?a. Attribute each operation to its selected profile while comparing shared registration/generation: same through reuse, replacement on restart. Other scenario roots remain independent. No scope expansion.


## Public helper calling convention clarification

Use _run(argv, cwd, timeout=SECONDS, extra_env=SCENARIO_ENV). Timeout and extra_env are keyword arguments; positional arguments beyond argv/cwd are unsupported. Helper evidence exists only after setUp. Prepare profile_roots/ bootstrap explicitly as in tester brief before configure/install; do all setup in start so Root can independently close on partial failure. Store inherited profiles.empty.cwd as the actual bootstrap path. Scenario get argv is [BIN,"service","get","env","M023_CHANNEL_MARKER"].
