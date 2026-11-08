# Bridge open classification — public tester brief v1.0

OPEN01–03. Planfirst; publicJSONL/CLIonly, no productionreads/introspection.
Launch opencode-rust bridge --bun ABS --host ABS. Correlated{id,ok,result|error},
nonemptyerrormessage;stdoutprotocolonly.
OPEN01 {id:1,op:open,mode:promise,directory:EXISTING_ABS,plugins:[MISSING_ABS]}
returnsOPEN_FAILED,cleanup,exit1. Effectequivalent. Import/setup/activation failures
samecategory. Successfulopen result{mode:promise|effect}. Malformedunsupported
mode,relative/nonstrdirectory,missing/nondirectoryworkspace,nonarrayplugins,
relative/nonstrpluginentries =>INVALID_REQUEST nonfatal; followingclose{id:2}
returnsnull,exit0. Emptypluginsvalid.
OPEN02 instance.open validfields importsfailed =>INSTANCE_FAILED,cleanup,
unrelatedinstancespreserved. Directoryexists/pluginpathsabsolute. Defaultfatal
semantics do notapplytoinstancefailure.
OPEN03 nativeCLIpluginselections requireexistingabsolute files/validcombinations;
invalidexit2 before ready/provider. Invalidnew session.create plugins{mode,paths}
returnsINVALID_REQUEST beforecreation/provider; repeatcreationsemanticsunchanged.
Retainedtest_bridge_m1a.py rununchanged. Onlyifessentialuncoveredboundary, own
newrust/e2e/test_bridge_open.py/dedicatedfixtures; noothertestwrites. Rootsupplies
binary/Bun/host/deps andrunsaffectedinstance/nativechecks. Safecommandfromrust/:
python3 -m unittest discover -s e2e -p test_bridge_m1a.py.
No installs/builds/realproviders/check-worktreemutation. Reportactualresults.
