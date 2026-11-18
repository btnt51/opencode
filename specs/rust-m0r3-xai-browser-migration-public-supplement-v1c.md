# Public operational supplement v1c — XM04 unchanged

Add result field databaseFile:{path:<sameabsolute databasePath>,
 before:{observedAt:<UTC ISO Z>,exists:false},
 afterMigration:{observedAt:<UTC ISO Z>,exists:true}|null,
 afterReadback:{observedAt:<UTC ISO Z>,exists:true}|null}.
Use public Bun.file(databasePath).exists(): beforeGraphA requirefalse; afterA fully
settles and beforeB opens requiretrue; afterB fullysettles requiretrue. Unreached
observations remainnull onfailure. Persistavailableobservations BEFOREassertions.
Never read DBcontents or requirebyteequality. Existing exact5credentialreadback and
allotherXM01–06 remainmandatory. Onecase/twographs, no extra operation.
