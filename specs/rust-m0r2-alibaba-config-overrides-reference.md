# Alibaba — three separate configuration outcomes

[Приёмка](rust-m0r2-alibaba-config-overrides-qualification.json),
[три карточки](evidence/rust-m0r2-alibaba-config-overrides/cases1.json).
Eachrepresents Alibaba.configure(input).model("qwen3.8-max"), unexecuted.

| Case | Input | ExpectedcompletebaseURL |
| --- | --- | --- |
| ALC-BASE | baseURLhttps://gateway.example/prefix only | https://gateway.example/prefix |
| ALC-PRECEDENCE | samebaseURL,regionfuture-region,workspaceIDignored | https://gateway.example/prefix |
| ALC-WORKSPACE | regioneu-central-1,workspaceIDllm-fixture,nobaseURL | https://llm-fixture.eu-central-1.maas.aliyuncs.com/compatible-mode/v1 |

Commonprovideralibaba/modelqwen3.8-max/routealibaba-chat/path/chat/completions.
ExplicitURLdoesnotgainAPIprefix; outputprecedencedoesnotimplynocomputationofhost.
Sharedaccepteddefaultproof reusedonlyforneutraldescriptor/sourceidentities; its
regionalbaseURLresult isnotinherited. Newbranchproofsspecifictoeachinput.
AllKsourcecontracts,Nunobserved; noauth/HTTP/serialization/catalog/Corequalification.
Eachleafhasindependentbudget/verdict; defaultleafunchanged. Errors/API/Corecasespending.
