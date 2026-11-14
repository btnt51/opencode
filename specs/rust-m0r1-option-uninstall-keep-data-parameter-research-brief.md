# Implementation brief v1 — uninstall keepData

Analyst: original_plan_contract. Task M0.29.r04.uninstall-keep-data-parameters,
attempt1/14. Coordinator owns docs/data; no production/tests/framework/apps.
Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

- KEEPD01: only remaining:cli:uninstall:param:keepData,4variants/6inputs/30dimensions.
  Prefix uninstall --force; omitted=false, bare --keep-data for valid/true=true,
  --keep-data=false=false, --no-keep-data=false, -d=true. Duplicate IDs retained.
- KEEPD02: docs cli.mdx615–630, commands.ts78–99 and pinned Effect4rc112 boolean
  parsing: defaultfalse/aliasd. keepConfig=false,dryRun=false,force=true. Handler
  independently skips Data/Config, always removes Cache/State and stops service.
  Force bypasses confirmation. Updater owned HOME/.opencode/bin selects curl;
  binary retained, manual rm printed, not executed.
- KEEPD03: directly reuse accepted keep-config historical-public1 C04/C05, do not
  duplicate snapshots/archive. Fixture C05-before: compiled A9.8.7/curl/Linux,
  owned service, disjoint appdirs, cleaned shell PATH, no sibling binary.
  Omitted exactC05; false/negated Ksyntax+C05N. True/valid/alias K independent
  flags+C04 Data-retention N+C05 Config-deletion N. C04 kept Data AND Config,
  removed Cache/State. True-only joint outcome derived, not literal capture.
- KEEPD04: natural0/signalnull/reaped, empty stderr, no timeout/fallback. False
  stdout C05oracle; true derived Data(keeping), noRemovedData, Configremoval
  retained, noC04ShellPATHline. False all4dirsabsent; true Data directory/marker
  retained, Config/Cache/State absent. Owned PID/listener stopped, binary mode/
  reported digest witness/sentinel retained. Snapshots prove directory/marker,
  not whole Data-tree byte equality. Accepted M0.22 qualification facts
  /independent_test/runtime_audit/complete_session_export_retained and
  /capability_capture/audit/complete_session_export_retained=true prove complete
  public Session export equality after C04 restart, not new true-only restart.
- KEEPD05: no mandatory runtime gap. Explicit booleans, /0 snapshot pointers,
  typed string witnesses, no raw recovery/whole-tree claim. Public tester gets
  existing source-free H + curated hash-bound session audit facts. Own keep-data
  specs/E/Q, reviewed projections/3routing/own budget only. Public PASS/CLEAR then
  exact1promotion961/8/969→962/7/969,4params15vars+2profiles,M028/65partial.
  Frozen76/250,193parents,738guidance,priorbudgets/evidence/M4 preserved.
  Never protected baseline-observations fixture; no app execution authorized.
