# Public test operation v1.5 — provider activation

Current acceptance: public tester brief v1.5 and immutable expected1.json. Older
operation versions are historical. Own only rust/e2e/tests/provider-activation/;
no production/source/old helpers reads, introspection, mocks or dependency installs.
Return plan first; coordinator reserves attempts and launches actual target once.

Workspace /home/btnt51/ai/opencode. Bun /home/btnt51/.bun/bin/bun version1.4.2.
Pinned packages /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/{core,server,schema,util}.
Own root node_modules/@opencode links may point there; effect link points to pinned
core/node_modules/effect4.0.0-rc.112. Never write below linked packages.
Own bunfig uses [test] with root="." and preload=[]. Actual command:

```sh
/home/btnt51/.bun/bin/bun test --no-env-file --no-install --config <ownbunfig> --timeout 240000 --bail=1 <ownserverfile>
```

Parse affected OWN Python via ast.parse and OWN TS via Bun.Transpiler before target;
no imports/evaluation/dependency traversal. Save paths/hashes/results. Positive parses
reused only for unchanged bytes. First failed gate ends attempt; cleanup thereafter.

Current target reuses component3: exact component code/output hashes, four env phases,
29checks, scope/process/root completion. No rerun/fake executedcomponent record.
Separate original component/server processes share no state. Component closure order
is ensuring(start),scoped,provide(layer), end after actual Promise settlement.

Coordinator target:

```sh
/usr/bin/unshare --user --map-root-user --mount --pid --fork --net --mount-proc /usr/bin/python3 <ownnamespace-launcher.py>
```
Inside bring up lo with absolute /usr/sbin/ip; save /proc/self/ns/{user,mnt,pid,net},
ip -j link show / route show table all before app imports/checks, including failure.
Allow lo only and loopback local/broadcast127/8,127.0.0.1,127.255.255.255,::1; forbid
nonlo/default/gateway/external routes. az absent in exact PATH/usr/bin:/bin:/usr/sbin
(stat/which only, never execute). No setup fallback.

Create owned server root via mkdtemp under /tmp outside user repo, with cwd/home/data/
cache/config/state/tmp/bin/log/repos. Explicit clean env before imports: PATH,LANG/LC,
owned XDG_DATA/CACHE/CONFIG/STATE_HOME,TMPDIR,OPENCODE_TEST_HOME plus own fixture paths.
Never assign HOME/CODEX_HOME or inherit secrets. Clear syntheticmarkers each phase.
Config canonical path ownedConfigDir/opencode.json. Save exact public options/path:

```ts
{
 hostname:"127.0.0.1",port:0,password:"AV_PASSWORD",
 database:{path:":memory:"},models:{fetch:false,snapshot:true},
 config:{directory:ownedConfigDir,file:configFile,project:false},
 fs:{filewatcher:false,fff:false},
}
```

ServerProcess.start<never,never>(options) needs Scope only, no extra Layer. address.port
builds origin; shutdown waits, not dispose. All HTTP in scoped Effect.promise.
Await complete startup{} and F3–F6 JSON replacements, save bytes/SHA, verify own
readback before reload. Basic opencode:AV_PASSWORD; no private Config API.

Settled-state precondition: ONE same-location GET/api/integration before F0 Provider
reads and after reload F3–F6. Save status/rawbody before parsing;200 envelope exact
owned location/data[]. IntegrationInfo requires id/name strings and methods/connections
arrays, optionalmetadata; not ProviderInfo activation/package. Barrier waitsactivation,
not successfulness of all plugins: full seven-phase Provider assertions stay mandatory.
F1/F2 env-only need no newbarrier. No retry, polling tillmatch or arbitrarysleep.
Totals5readiness200,28Provider200,4reload204. Save rawHTTP before requiredschema,
location/activation/list/name checks; invaliddata fails currentphase immediately.

Server240s/overall390s/actualscopeclose10s. Server pipe ensuring(start),scoped;
sync timestampfiles, end only after actual Promise settles. Validate final numeric
elapsed0…10000 even if childexited betweenpolls. Missingmarkers never mean0success.
Child before process exit probes own listener afterscope: only ECONNREFUSED provesclosed.
Timeout/othererror fails. Parent rawstdout/stderr go directlytofile, poll markers and
child/deadlines without blocking lines. Root lifetime including setup protectedbyfinally;
bounded waits, signals only owned group, reap/remove root, record actualcleanup.
Freeze namedfirstfailure phase/check/actual/expected orsafeoperationcategory/type;
cleanup separately, no production stacks. Forced termination cannot be gracefulPASS.

Only metadata APIs/synthetic inputs; no model/auth/ADC/IAM/credential-file APIs.
Raw logs for coordinator/reviewer, tester reads public JSON only. Report by message;
coordinator owns specs JSON. Failed3/4 pre-readiness results remain failed, not filename
bug proof. Current N qualifies canonicalrecipe only; otherfilename support is sourceK.
