# Alibaba Core/settings — implementation brief v1.1

Analyst: original_plan_contract. Task M0.32.r01.provider-alibaba.core-overlay-settings,
attempt 1/14. Coordinator owns documentation/data; production writes NONE.
Five unevaluated declarative specimens, configuration records are field projections,
not proven complete Schema instances.

ACS01: publish these exact inputs and expected K projections:

- ACS-OVERLAY: base {region:"ap-southeast-1",nested:{a:1,b:1},list:[1],keep:"yes"};
  overlay {nested:{b:2},list:[2],keep:"",nil:null,flag:false}; result
  {region:"ap-southeast-1",nested:{a:1,b:2},list:[2],keep:"",nil:null,flag:false}.
- ACS-DOCUMENTS: target alibaba; initial {region:"ap-southeast-1",nested:{a:1}}.
  Ordered projections: document.info.providers.alibaba.settings={workspaceID:"llm-fixture",nested:{b:1}};
  directory.path="/synthetic"; document.info.providers["other-provider"].settings={region:"ignored"};
  document.info.providers.alibaba.settings={region:"eu-central-1",nested:{b:2}}.
  Result {region:"eu-central-1",workspaceID:"llm-fixture",nested:{a:1,b:2}}.
- ACS-PACKAGES: context providerID alibaba; @ai-sdk/openai-compatible →
  @opencode/ai/providers/alibaba/chat; @ai-sdk/anthropic → same prefix/messages;
  @ai-sdk/openai → same prefix/responses. Normalize
  @opencode-ai/ai/providers/alibaba/chat → @opencode/ai/providers/alibaba/chat.
  Package selection does not rename registry provider ID.
- ACS-FILTER: both modelSettings/nativeSettings project
  {region:"ap-southeast-1",timeout:2,marker:"keep"} to {region:"ap-southeast-1",marker:"keep"}.
  Complete removed-key sets: modelSettings [chunkTimeout,timeout,transport];
  nativeSettings [chunkTimeout,compaction,fetch,timeout,transport].
- ACS-SETTINGS: top-level Alibaba.model/messagesModel/responsesModel, ID qwen3.8-max,
  input {region:"ap-southeast-1",headers:{"x-test":"fixture"},body:{extension:true},marker:"keep"}.
  Project provider-options {marker:"keep"}, HTTP-body default {extension:true},
  preserved headers, provider alibaba. Routes alibaba-chat/messages/responses;
  chat/responses baseURL https://dashscope-intl.aliyuncs.com/compatible-mode/v1,
  messages https://dashscope-intl.aliyuncs.com/apps/anthropic/v1;
  respective paths /chat/completions, /messages, /responses.

ACS02–03: reuse pinned baseline and accepted eight direct AI outcomes. Trace actual
Core provider/model overlay → native filtering → module Settings boundary separately.
mergeOverlay recurses on records, replaces arrays/scalars/null/empty values. Supplied
entry order is not discovery order. Exported fold helper is not automatic Alibaba
integration. Inspect necessary declarations/tests only; tests remain expectations.
No module/config evaluation, credentials/template application, environment reads,
wire serialization, model/catalog success or Core-wide acceptance. All K; N unobserved.

ACS04: compact five-card table/shared references, independent documentary QA and
read-only review. Allowed specs/rust-m0r2-alibaba-core-settings-*, matching evidence,
own counter, one leaf row/short notices. Preserve193 parent statuses43/58/92,
M0 30/65,matrix968/1/969 and unrelated work. First failed check STOP/report.
Remaining: discovery order, credential/config-template paths, model/variant selection
and errors, other provider/placement equivalence classes. Do not accept full r01.
