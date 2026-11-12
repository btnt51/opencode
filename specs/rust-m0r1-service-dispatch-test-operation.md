# M0.23.a public operation v1.0.0

Follow public testerbrief and existing public helper operation. Supplied ROOT_TUI_COMMAND_JSON=P (completeargv), ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON (completeargv), ROOT_TUI_SOURCE_RUNTIME_JSON with bunfig/tsconfig/dependency paths+hashes, ROOT_TUI_ARTIFACT_DIR outside disposableRoot, OPENCODE_BUN. Helper normalcall _run(argv,cwd,timeout=30,input_text=None,extra_env=None); recordkeys process_started,exit,stdout,stderr,timed_out,reaped,signal,elapsed_seconds,completed_monotonic,completed_at_utc; preserve supplemental fallback/partial facts. Expected sourcepreflight exit0/stoppedLF/stderr empty; P--version exit0/opencode vlocalLF/stderr empty.

No real installedservice/config/home changes. Source-runtime uses actualHOME with isolated OPENCODE_TEST_HOME/XDG/config/tempunderownedRoot; do not impose a fake extra requirement that baseHOME isinsidefixture. Validate all applicationpaths insideowner; never user service discovery. Importapproved MODULE only so unittestdiscovery doesn't run inheritedMCPtest. Register cleanup BEFORE helper.setUp; assign fields oninner BEFORE configure/install. Savewholeevidence after every result and afteractualhelpercleanup evenifpriorfailure; independentcleanup stages.

Before/after EACH3calls inspect only owned config/registration/tempfiles/DBnodepresence (type/path, NOTcontents). Exact paths will be bound in Root public capture clarification before finalGO; don't infer private storage paths. Preserve runtime-created dir/log observations. Root owns process/listener auditing.

Capture mode may expose module-local fixture class start/run_capture/close (or documented equivalent), which Root imports/calls normally. It is capabilitycapture, not independentacceptance; final one-test assertions wait Rootcaptured exact stdout/stderr/exits. No new framework/sourcepatch/testhelperimplementation reads. CLI30s, cleanup/listener10s.


## Source-local path observations (accepted public state contract)

Derive exactownedpaths from documented inner.environment fields, not guessed
private storage: configdir=OPENCODE_CONFIG_DIR; statedir=XDG_STATE_HOME/opencode;
datadir=XDG_DATA_HOME/opencode. Snapshot configdir/service-local.json and legacy
configdir/service.json, plus each .tmp; statedir/service-local.json and
statedir/service.json; datadir/opencode-local.db and its -wal/-shm nodes.
Config/registration bytes may be read if unexpectedlypresent; database contents
MUST NOT be read (presence/kind only). Record selected registration temporary
files visible in ownedstatedir; all declared config/registration/DBnodes startabsent
and remainabsent. Existing opencode.json fixture is not a serviceconfig; preserve
its actual bytes. Do not require unchanged whole runtime/logtree.
