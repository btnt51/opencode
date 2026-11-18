# Public contract v1 — Alibaba native chat reference

All S cases are source K. S01: TypeScript `{region:"ap-southeast-1"}`, selector `model`, modelID `qwen3.8-max`. S02: same options/selector, modelID `owned-unknown-model`. S03: same options, selector `chat`, known ID. S04: `{region:"ap-southeast-1",baseURL:"https://owned.invalid/v1"}`, selector `model`, known ID.

Their expected stage is `descriptor`, with `{provider:"alibaba",modelID:<supplied ID>,routeID:"alibaba-chat",baseURL:"https://dashscope-intl.aliyuncs.com/compatible-mode/v1",declaredPath:"/chat/completions"}`. S04 substitutes only its exact supplied baseURL.

S05: TypeScript `{region:"eu-central-1"}`, expected configuration error `{_tag:"ProviderConfiguration",provider:"alibaba",message:"Alibaba region eu-central-1 requires workspaceID or baseURL"}`. S06: untyped JavaScript `{}`, error with same tag/provider and message `Alibaba requires region or baseURL`. Both use selector/modelID null; configure fails first. S06 is an invalid typed Config example, with no unsafe cast or execution requested.

Candidate: schemaVersion1, task M0.32.r06, story_id1-009, pinned baseline, dependency `{task:"M0.32.r05",path,sha256,accepted:true}`, route `alibaba-chat`, cases:Array6, acceptedReuse:Array2, retainedOwners:Array, counts:Object, new_Original_runs0, new_runtime_tests0, whole_M032_accepted false, whole_epic_accepted false.

SourceCase: `{id,kind:"K",input:{language:"typescript"|"javascript",options:Object,selector:"model"|"chat"|null,modelID:string|null},expected:{stage:"descriptor",descriptor:Object}|{stage:"configuration",error:Object},refs:Array<Ref>,scope:string}`. ReuseCase: `{id:"N01"|"N02",authorityID:"DIRECT9",caseID:"AL01"|"AL08",kind:"N",runtimeOrigin:9,projectionRef:Ref,scope:string}`. N01/02 preserve supplement v1a, not new S-case observations.

Manifest decode:Array<{path,sha256,role}>, hashOnly:Array<{path,sha256}>, formats:Record<path,"json"|"markdown-utf8">, candidate:Ref, expected:Ref. Ref `{path:string,sha256:string,pointer:string}`; empty pointer means whole JSON/Markdown document. Resolve relative paths under `/home/btnt51/ai/opencode`. Only decode allowlist grants reading; embedded references do not. Hash-only never decoded. Join IDs, not unrelated array positions. Candidate equality to expected does not replace independent source verification.
