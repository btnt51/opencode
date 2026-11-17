# Public schema and references v1a — CL01–CL06

Baseline: 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. All keys required; unknown keys fail.
Positive integers exclude booleans. Identified record arrays are sets: duplicate IDs
fail and normalized sorted records compare exactly. Binding arrays equal the permitted
set, not a subset. Reference case IDs and runtime origins remain exact unique sets.

```text
Reference={id:string,kind:K|N,scope:string,classification:source|literal|composed,
 runtimeAttempts:positiveInteger[],caseIDs:string[]}
Authority={id:string,path:string,sha256:lowercase64Hex,baseline:string,accepted:true,
 acceptanceAttempt:positiveInteger,references:Reference[]}
Binding={authorityID:string,referenceID:string}
Claim={id:string,status:covered_N|covered_K|covered_K_N|owned_elsewhere,
 owner:string,limits:string,classification:source|literal|composed|owned,bindings:Binding[]}
```

K references have empty runtimeAttempts/caseIDs. N references bind exact accepted
cases and runtime origins; composed references cannot be relabeled literal.

```text
oracle={schemaVersion:1,baseline:string,authorities:Authority[12],
 historicalCoverage:{path:string,sha256:lowercase64Hex},expectedClaims:Claim[18],
 broaderOwners:[{id:string,owner:string}][20],
 applicability:{namespaces:43,providerIDs:38,paths:76,boundaries:27,pluginDeclarations:31},
 counts:{M0:"30/65",parents:{accepted:43,partial:58,open:92},CLI_matrix:"968/1/969"}}
candidate={schemaVersion:1,task:"M0.32.r02.closeout",baseline:string,
 authorities:Authority[12],historicalCoverage:{path:string,sha256:lowercase64Hex},
 claims:Claim[18],broaderOwners:[{id:string,owner:string}][20],
 applicability:<same typed shape>,counts:<same typed shape>,newOriginalRuns:0,
 whole_r02_accepted:true,whole_M032_accepted:false,whole_epic_accepted:false}
report={schemaVersion:1,verdict:PASS|FAIL,inputHashes:{candidate:hash|null,oracle:hash|null},
 checks:[{requirement:CL01..CL06,pass:boolean,errors:string[]}]}
```

Always emit all six checks in CL order. A readable malformed JSON input still has its
raw byte hash; an unreadable input may have null. Public consistency validation does
not replace canonical provenance audit. Oracle expectedClaims is the complete allowed
projection, including classification/bindings. Historical full rows remain immutable.

| Claim | Exact bindings (authority:reference) |
| --- | --- |
| G1.ENV | ALIBABA:N-ALIBABA-CD |
| G1.SAVED | SWITCH:N-CLI-SWITCH-V |
| G1.RULES; G1.LIFECYCLE | APPLICABILITY:K-G1 |
| CONFIG.PUBLICATION | APPLICABILITY:K-GROUPS; CG:N-CG5 |
| ACTIVATION.ELIGIBILITY | APPLICABILITY:K-GROUPS; AV:N-AV-COMPONENT3; AV:N-AV-SERVER5 |
| BOOT.PUBLICATION | APPLICABILITY:K-GROUPS; CG:N-CG5; AV:N-AV-SERVER5 |
| DIRECT.RULES | R01:K-PROFILES43 |
| DIRECT.RESOLUTION | R01:K-PROFILES43; DIRECT:N-DIRECT9 |
| ADC.RULES | R01:K-PROFILES43; APPLICABILITY:K-BOUNDARIES27 |
| ADC.RESOLUTION | ADC.RULES bindings; ADC:N-ADC6; DIRECT:N-DIRECT-VERTEX |
| IAM.RULES | R01:K-PROFILES43; APPLICABILITY:K-BOUNDARIES27 |
| IAM.RESOLUTION | IAM.RULES bindings; IAM:N-IAM4; DIRECT:N-DIRECT-BEARER |
| LOCAL.INITIAL | APPLICABILITY:K-GROUPS; LOCAL:N-LOCAL6 |
| LOCAL.CATALOG; OTHER.OWNERS | APPLICABILITY:K-GROUPS |
| EXTERNAL.INITIAL | APPLICABILITY:K-BOUNDARIES27; EXTERNAL:K-EXTERNAL-INITIAL; EXTERNAL:N-EXTERNAL7 |
| EXTERNAL.BROADER | APPLICABILITY:K-BOUNDARIES27 |

Changed rows: DIRECT.RESOLUTION, ADC.RESOLUTION, IAM.RESOLUTION, LOCAL.INITIAL,
EXTERNAL.INITIAL: open_N→covered_K_N, classification composed. Thirteen other
id/status/owner/limits projections unchanged. Four owned_elsewhere rows classify owned.
Other classifications and full exact case sets are frozen in independent oracle.

Public reference groups: Alibaba N01–05; switch auth-switch-connection-omitted/profileV;
CG C1–C7; AV component3 phases none0/A/B/none1 and server5 phases F0–F6. DIRECT9 uses
its exact accepted78case IDs; DIRECT-VERTEX VR01–04/VC01–03/VM01–02/VS01–02;
DIRECT-BEARER BR01–04/BM01–04. ADC6 has16root/child/metadata/file cases; IAM4 has16
BD/MR/MC cases; LOCAL6 four success/empty/HTTP/decode-show cases. EXTERNAL7 has the
accepted12cases (Cohere, five factory cases, unsupported dispatch, five OAuth begin/cancel).
No token completion/renewal or universal per-site observation follows from those cases.

Required authority IDs: R01, ALIBABA, SWITCH, APPLICABILITY, CG, AV, RC, DIRECT, ADC,
IAM, LOCAL, EXTERNAL. Card metadata/path/hash/scope is frozen by coordinator before
writer starts; canonical files are outside tester reading scope. Inputs:
specs/evidence/rust-m0r2-initial-closeout/oracle1.json and candidate1.json.
