# DIRECT9 public projection v1a

MS01–06 unchanged. Approved projection `{schemaVersion:1,authority:{path,sha256,accepted:true},runtimeOrigin:9,publicOracle:{path,sha256},records:Array<Record>}`. Record `{caseID,input:Object,expected:Object,visibleActual:Object,origin:{path,sha256,lineNumber},acceptanceScope:string}`.

AL01: input options `{baseURL:"<owned origin>",apiKey:"OPT"}`, modelID `qwen3.8-max`, bindings `{DASHSCOPE_API_KEY:"ENV1",ALIBABA_API_KEY:"ENV2"}`. Expected `{tag:"Success",headers:{authorization:"Bearer OPT","x-dr-keep":"KEEP"}}`; visibleActual `{tag:"Success",headers:{authorization:"<redacted>","x-dr-keep":"KEEP"}}`; completed origin line2.

AL08: input options `{baseURL:"<owned origin>"}`, same modelID, bindings `{}`. Expected and visibleActual `{tag:"ConfigError",name:"ConfigError"}`; origin line16. Error message unfixed. Missing authentication differs from S06 missing placement.

Both call first route.auth.apply using the accepted public operation. N01 is the accepted exact in-memory assertion against this oracle, with redacted serialized authorization. It does not claim independently visible Bearer OPT capture. Public oracle `/home/btnt51/ai/opencode/specs/rust-m0r2-native-auth-resolution-public-operation-v1.1.md` SHA1ab3a451a1c036e6a6d01e14006bfa357620792955b748f47342b0d97c91b619. Raw origin JSONL SHAbeba634ee44f4ed81cd7b86260281dcdeaaefd7a6da71d8793f385420dc9a3e6 remains hash-only. Public QA reads only approved projection/oracle/qualification, never raw trace or applicability source facets.
