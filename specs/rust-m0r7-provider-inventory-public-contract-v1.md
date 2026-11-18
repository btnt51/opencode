# Public contract v1 — provider inventory reconciliation

Candidate schemaVersion1, task M0.32.r07, story_id1-010, pinned baseline; dependencies:Array<AuthorityCard>; domains:Object<string,Array<InventoryRow>>; leafAuthorities:Array<AuthorityCard>; history:{preservedLeafBudgets:Array}; capabilityHandoff:Object; behaviorResiduals:Array<Residual>; unmappedInventoryIDs:[]; new_Original_runs0; new_runtime_tests0; whole_M032_accepted false; whole_epic_accepted false; counts:approved unchanged object.

InventoryRow `{id:string,attributes:Object,phaseBindings:Array<{phase:"r01"|"r02"|"r03"|"r04"|"r05"|"r06",disposition:"covered_K"|"covered_N"|"covered_K_N"|"source_not_applicable"|"caller_owned"|"residual",evidenceIDs:string[],residualIDs:string[],reason:string}>}`. Every row has at least one justified applicable phase; no six-entry requirement.

AuthorityCard `{id:string,task:string,ref:Ref,accepted:true,acceptedAttempt:positive integer|null,evidence:Array<{id:string,kind:"K"|"N",relation:"literal"|"composed",scope:string,ref:Ref}>}`. Optional qualificationTask/runtimeOrigins follow supplements v1a/v1b. Evidence IDs globally unique; phase references resolve exactly. Shared identifiers do not merge behavior evidence.

Residual `{id,domain,inventoryID,claim,owner,reason,requiredFor:"retained_behavior"}`. No unmapped IDs may remain. Named behavior residuals can remain without blocking acceptance of a complete reconciliation. Parent M0.32 remains partial.

Manifest decode:Array<{path,sha256,role}>, hashOnly:Array<{path,sha256}>, formats:Record<path,"json"|"markdown-utf8">, candidate:Ref. Ref `{path:string,sha256:string,pointer:string}`; empty pointer means whole JSON/Markdown. Resolve relative paths under `/home/btnt51/ai/opencode`. Only manifest decode grants content access. Hash-only files are bytes only. Join domain+ID/task/authority labels, never inferred positions; no undocumented order/nonempty-pointer/substring assertions.
