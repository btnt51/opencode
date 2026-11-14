# Alibaba Core/settings — public tester brief v1.1

Task M0.32.r01.provider-alibaba.core-overlay-settings, attempt 1/14.
Documentary validation only: plan first, await READY. Exact allowlist follows.
Manual read/hash commands; no application/imports, raw source/helper bodies,
environment/credentials, network/models, validator programs or edits.

ACS01: require all five cards with these exact input/output projections:

1. ACS-OVERLAY: base {region:"ap-southeast-1",nested:{a:1,b:1},list:[1],keep:"yes"};
   overlay {nested:{b:2},list:[2],keep:"",nil:null,flag:false}; expected
   {region:"ap-southeast-1",nested:{a:1,b:2},list:[2],keep:"",nil:null,flag:false}.
2. ACS-DOCUMENTS: target alibaba; initial {region:"ap-southeast-1",nested:{a:1}};
   ordered record projections:
   [{type:"document",info:{providers:{alibaba:{settings:{workspaceID:"llm-fixture",nested:{b:1}}}}}},
   {type:"directory",path:"/synthetic"},
   {type:"document",info:{providers:{"other-provider":{settings:{region:"ignored"}}}}},
   {type:"document",info:{providers:{alibaba:{settings:{region:"eu-central-1",nested:{b:2}}}}}}].
   Expected {region:"eu-central-1",workspaceID:"llm-fixture",nested:{a:1,b:2}}.
   Records are unevaluated field projections, not complete validated Schema instances.
3. ACS-PACKAGES: providerID alibaba. @ai-sdk/openai-compatible →
   @opencode/ai/providers/alibaba/chat; @ai-sdk/anthropic →
   @opencode/ai/providers/alibaba/messages; @ai-sdk/openai →
   @opencode/ai/providers/alibaba/responses. Old native scope
   @opencode-ai/ai/providers/alibaba/chat → @opencode/ai/providers/alibaba/chat.
   Package selection does not rename registry provider ID.
4. ACS-FILTER: modelSettings and nativeSettings both project
   {region:"ap-southeast-1",timeout:2,marker:"keep"} to {region:"ap-southeast-1",marker:"keep"}.
   Complete removed-key sets: modelSettings [chunkTimeout,timeout,transport];
   nativeSettings [chunkTimeout,compaction,fetch,timeout,transport].
5. ACS-SETTINGS: top-level Alibaba.model/messagesModel/responsesModel; ID qwen3.8-max;
   input {region:"ap-southeast-1",headers:{"x-test":"fixture"},body:{extension:true},marker:"keep"}.
   Expected provider-options {marker:"keep"}, HTTP-body default {extension:true},
   supplied headers preserved, provider alibaba. Chat/messages/responses select
   alibaba-chat/alibaba-messages/alibaba-responses. Chat/responses baseURL
   https://dashscope-intl.aliyuncs.com/compatible-mode/v1; messages baseURL
   https://dashscope-intl.aliyuncs.com/apps/anthropic/v1. Respective paths
   /chat/completions, /messages, /responses. These are declared defaults/descriptors,
   not outgoing headers/body or actual runtime results. Marker forwarding does not
   prove supported wire-option behavior.

ACS02–03: all inputs unevaluated and results K; N remains unobserved. Verify evidence
identities, accepted references and limits. Supplied document order is not config
file discovery order. A folding helper does not prove automatic Alibaba integration.
Direct AI Settings adaptation and general Core boundary remain distinct. No credential,
template, serialization, catalog/model success or actual configuration mutation accepted.

ACS04: inspect all five cards/material references. First failed check STOP/report.
PASS/reviewer CLEAR accept this leaf only. Parents43/58/92, M0 30/65 and matrix968/1/969
unchanged. Other configuration/provider cases remain open.
